"""LUCA review exports and the page's bottom-line numbers, all from one computation.
in:  site/data/cand.json (queue rows with AI calls, step site), the scored layers (IDs and attributes), and when present
     W/aicheck/tags.csv (step tags) or else W/aicheck/ranked_adds.csv (step rank), W/aicheck/unchecked_est.json (step
     estimate), W/aicheck/single_unit.json (step single_unit), W/sweep/summary.json (step sweep)
out: site/data/candidates.csv (one row per queue entry: spot, suggested action, source IDs), blocks.csv (2020 blocks
     with any count), <name>_luca_review.zip (GeoPackage, EPSG:4326), xinfo.json, bdetail.json, and 'bridge' in
     summary.json. Street addresses are never written.
"""
import json, os, zipfile

from .. import worklist as wl
from ..rules import unchecked

NORM = {'dwelling': 'home', 'none': 'no building'}
QN = {'a': 'Address point, no footprint within 30 m', 'b': 'Footprint, no address point within 30 m',
      'l': 'Lidar roof on no map, no address point within 30 m', 'e': 'FEMA residential structure, no address point within 30 m',
      'p': 'Address point at a footprint, nearest FEMA structure within 30 m not residential (or none)'}
HOW_FOUND = {'B': 'footprint, no address', 'L': 'lidar roof, no footprint or address', 'E': 'FEMA only, no footprint or address'}
TAG_ACTIONS = ('add', 'add, check location', 'possible duplicate', 'no action')
NEW_UNIT = ('add', 'add, check location')
BLANK = ['fema_build_id', 'fema_occ_cls', 'fema_prim_occ', 'fema_sec_occ', 'fema_outbldg', 'fema_height_m', 'fema_image_date', 'fema_val_method',
         'overture_building_id', 'footprint_source', 'overture_address_id', 'nad_uuid', 'lidar_roof_id']
BASE_COLS = ['key', 'spot_id', 'primary', 'suggested_action', 'queue', 'block_geoid20', 'lat_wgs84', 'lon_wgs84', 'ai_call', 'ai_check', 'first_call', 'ai_note']
SRC_COLS = ['size_m2', 'nearest_address_m', 'source_id', 'fema_build_id', 'fema_occ_cls', 'fema_prim_occ', 'fema_sec_occ', 'fema_outbldg', 'fema_height_m',
            'fema_image_date', 'fema_val_method', 'overture_building_id', 'footprint_source', 'overture_address_id', 'nad_uuid', 'nearest_fema_class_30m',
            'lidar_roof_id', 'same_spot_as']


def lidar_id(g):
    """Stable lidar roof ID: centroid on a 10-unit grid in proj_crs."""
    c = g.centroid; return f'LIDAR-{int(round(c.x / 10)) * 10}-{int(round(c.y / 10)) * 10}'


def how_found(key, same_spot_as):
    """What found a possible add: a footprint, a lidar roof, or FEMA alone (a FEMA spot takes what shares its spot)."""
    t = key[0].upper(); s = same_spot_as or ''
    return HOW_FOUND['B' if t == 'B' or 'B' in s else 'L' if t == 'L' or 'L' in s else 'E']


def table(C0, rows):
    """One record per site row (candidate table) and the outline polygons, from cand.json and the source layers."""
    import pandas as pd, geopandas as gpd
    P = C0.proj_crs
    es = pd.read_csv(C0.w('det', 'e_scored.csv')).set_index('ekey')
    FE = gpd.read_parquet(C0.d('fema.parquet')); FE['BUILD_ID'] = FE.BUILD_ID.astype(str); FEa = FE.drop(columns='geometry').set_index('BUILD_ID')
    FEpoly = gpd.read_file(C0.w('det', 'fema_noaddr.gpkg')); FEpoly['BUILD_ID'] = FEpoly.BUILD_ID.astype(str); FEpoly = FEpoly.set_index('BUILD_ID')
    AD = gpd.read_file(C0.w('addr_scored2.gpkg'))
    adp = pd.read_parquet(C0.d('addresses.parquet'), columns=['id', 'sources']).set_index('id')
    nad = {i: next((s.get('record_id') for s in src if s.get('dataset') == 'National Address Database'), None) for i, src in adp.sources.items()}
    B = gpd.read_file(C0.w('bldg_scored2.gpkg')); LI = gpd.read_file(C0.w('lidar_scored.gpkg')).to_crs(P)
    recs, outl = [], []
    for r in rows:
        k, t, lon, lat = r[0], r[1], r[2], r[3]; R = r[7] or {}; I = r[8]; i = int(k[1:]) if t != 'e' else None
        rec = dict(key=k.upper(), queue=QN[t], lat_wgs84=lat, lon_wgs84=lon, size_m2=I.get('area'),
                   nearest_address_m=(0 if t in ('a', 'p') else (I.get('dad') if I.get('dad') is not None else '>100')),
                   ai_call=NORM.get(R.get('call'), R.get('call')) or 'not checked', ai_check=('full' if R.get('full') else 'sample') if R else '',
                   first_call=R.get('first', ''), ai_note=R.get('note', ''),
                   **dict.fromkeys(BLANK, ''),
                   nearest_fema_class_30m=(AD.loc[i, 'fe_kind'] if isinstance(AD.loc[i, 'fe_kind'], str) else 'none') if t in ('a', 'p') else '')
        if t == 'e':
            bid = str(es.loc[k, 'key'])[1:]; a = FEa.loc[bid]
            rec.update(source_id='FEMA ' + bid, fema_build_id=bid, fema_occ_cls=a.OCC_CLS, fema_prim_occ=a.PRIM_OCC, fema_sec_occ=a.SEC_OCC or '',
                       fema_outbldg=a.OUTBLDG or '', fema_height_m=a.HEIGHT,
                       fema_image_date=str(pd.to_datetime(a.IMAGE_DATE, unit='ms').date()) if pd.notna(a.IMAGE_DATE) else '', fema_val_method=a.VAL_METHOD)
            if bid in FEpoly.index: outl.append(dict(key=k.upper(), outline='FEMA structure', geometry=FEpoly.loc[bid, 'geometry']))
        elif t in ('a', 'p'):
            aid = AD.loc[i, 'id']; rec.update(source_id='Overture address ' + aid, overture_address_id=aid, nad_uuid=nad.get(aid) or '')
        elif t == 'b':
            b = B.loc[i]; rec.update(source_id='Overture building ' + b.id, overture_building_id=b.id, footprint_source=b.src)
            outl.append(dict(key=k.upper(), outline='Footprint', geometry=gpd.GeoSeries([b.geometry], crs=B.crs).to_crs(P).iloc[0]))
        else:
            g = LI.loc[i, 'geometry']; lid = lidar_id(g); rec.update(source_id=lid, lidar_roof_id=lid)
            outl.append(dict(key=k.upper(), outline='Lidar roof', geometry=g))
        recs.append(rec)
    return pd.DataFrame(recs), outl, AD


class Tags:
    """The LUCA tagger's tags on the possible adds (step tags). Tier t counts the adds tagged as a new unit and lived
    in t or more; tier 1 counts every possible add, tier 0 none."""
    file = 'tags.csv'; cols = ['add_rank', 'tag_luca_action', 'tag_lived_in', 'tag_structure', 'tag_how_found', 'tag_confidence', 'tag_note']
    ints = ['add_rank', 'tag_lived_in']; text = {'tag_note': str}; tiers = (5, 4, 3, 1, 0)

    def __init__(self, A): self.A = A; self.NU = A[A.tag_luca_action.isin(NEW_UNIT)]
    def counted(self, t): return self.A if t == 1 else self.NU[self.NU.tag_lived_in >= t]

    def block_cols(self):
        NU = self.NU; return {'new_units_lived_in_4_5': NU[NU.tag_lived_in >= 4], 'new_units_lived_in_3': NU[NU.tag_lived_in == 3]}

    def sc(self, ks):
        nu = ks.tag_luca_action.isin(NEW_UNIT)
        return [int((nu & (ks.tag_lived_in == t)).sum()) for t in (5, 4, 3)] + \
               [int((ks.suggested_action.str.startswith(wl.ADD) & ~(nu & (ks.tag_lived_in >= 3))).sum())]

    def xinfo(self, r):
        return [int(r.add_rank), int(r.tag_lived_in), r.tag_structure, r.tag_note if isinstance(r.tag_note, str) else '', r.tag_luca_action, r.tag_how_found, r.tag_confidence]

    def summary(self):
        A, NU = self.A, self.NU
        return dict(tags=dict(
            total=int(len(A)), action={a: int((A.tag_luca_action == a).sum()) for a in TAG_ACTIONS},
            new5=int((NU.tag_lived_in == 5).sum()), new4=int((NU.tag_lived_in == 4).sum()), new3=int((NU.tag_lived_in == 3).sum()),
            new_check_loc45=int(((NU.tag_luca_action == 'add, check location') & (NU.tag_lived_in >= 4)).sum()),
            dup45=int(((A.tag_luca_action == 'possible duplicate') & (A.tag_lived_in >= 4)).sum()),
            structure={k: int(v) for k, v in NU[NU.tag_lived_in >= 3].tag_structure.value_counts().items()},
            structure45={k: int(v) for k, v in NU[NU.tag_lived_in >= 4].tag_structure.value_counts().items()},
            nonhome={k: int(v) for k, v in A[A.tag_luca_action == 'no action'].tag_structure.value_counts().items()},
            found={h: dict(all=int((A.tag_how_found == h).sum()), new45=int(((NU.tag_how_found == h) & (NU.tag_lived_in >= 4)).sum()),
                           new3=int(((NU.tag_how_found == h) & (NU.tag_lived_in == 3)).sum()),
                           dup=int(((A.tag_how_found == h) & (A.tag_luca_action == 'possible duplicate')).sum()),
                           none=int(((A.tag_how_found == h) & (A.tag_luca_action == 'no action')).sum())) for h in HOW_FOUND.values()},
            lived={str(t): int((A.tag_lived_in == t).sum()) for t in (5, 4, 3, 2, 1)}))


class Occupancy:
    """The occupancy scores of the possible adds (step rank): tier t counts the adds scored t or more (0: none)."""
    file = 'ranked_adds.csv'; cols = ['add_rank', 'occupancy_score', 'occupancy_type', 'occupancy_cues', 'occupancy_concern']
    ints = ['add_rank', 'occupancy_score']; text = {'occupancy_cues': str, 'occupancy_concern': str}; tiers = (5, 4, 3, 2, 1, 0)

    def __init__(self, A): self.A = A
    def counted(self, t): return self.A[self.A.occupancy_score >= t]
    def block_cols(self): return {'adds_lived_in_clearly': self.A[self.A.occupancy_score == 5], 'adds_lived_in_probably': self.A[self.A.occupancy_score == 4]}
    def sc(self, ks): return [int(((ks.occupancy_score == t) & ks.suggested_action.str.startswith(wl.ADD)).sum()) for t in (5, 4, 3, 2, 1)]

    def xinfo(self, r):
        s = lambda v: v if isinstance(v, str) else ''
        return [int(r.add_rank), int(r.occupancy_score), r.occupancy_type, s(r.occupancy_cues), s(r.occupancy_concern)]

    def summary(self):
        return dict(add_scores={str(k): int(v) for k, v in self.A.occupancy_score.astype(int).value_counts().sort_index(ascending=False).items()})


def add_review(C0, C):
    """Join the tags (or else the occupancy ranks) onto the possible adds. Returns (C, mode or None)."""
    import numpy as np, pandas as pd
    for M in (Tags, Occupancy):
        f = C0.w('aicheck', M.file)
        if not os.path.exists(f): continue
        rk = pd.read_csv(f, dtype=M.text); rk['key'] = rk.key.str.upper()
        C = C.drop(columns=[c for c in M.cols if c in C.columns]).merge(rk[['key'] + M.cols], on='key', how='left')
        ad = C.suggested_action.str.startswith(wl.ADD)
        assert C.loc[ad, 'add_rank'].notna().all(), f'a possible add is missing from {M.file}'
        C.loc[~ad, M.cols] = np.nan
        for c in M.ints: C[c] = C[c].astype('Int64')
        return C, M(C[ad])
    for c in Occupancy.cols: C[c] = np.nan
    return C, None


def removes(C0, br):
    """Existing addresses: the random-sample check (step estimate) and the single-unit gap (step single_unit)."""
    E, S = C0.w('aicheck', 'unchecked_est.json'), C0.w('aicheck', 'single_unit.json')
    if not os.path.exists(E): return None
    e = json.load(open(E)); sh = e['share']; pct = lambda v: round(100 * v, 1)
    out = dict(sample=e['n'], sample_home_pct=pct(sh['home'][0]), sample_unclear_pct=pct(sh['unclear'][0]), sample_nohome_pct=pct(sh['nohome'][0]),
               sample_nohome_lo=pct(sh['nohome'][1]), sample_nohome_hi=pct(sh['nohome'][2]),
               nohome_points=round(e['N'] * sh['nohome'][0]), nohome_lo=round(e['N'] * sh['nohome'][1]), nohome_hi=round(e['N'] * sh['nohome'][2]),
               gone=e['calls'].get('no building', 0), nonhome=e['calls'].get('non-home', 0), **C0.unchecked.get('recheck', {}))
    if os.path.exists(S) and 'tiers' in br:
        su = json.load(open(S)); g = wl.single_unit_gaps(br, su, C0.apartments.official_units)
        out.update(apt_official_units=g['apt_units_used'], apt_buildings=su['apt_buildings'], apt_ai_units=su['apt_units'], apt_points=su['apt_points'],
                   sample_corr=su['sample_corr'], maf_su=g['maf_su'], pts_su=g['pts_su'], gap0=g['gap0'], gap45=g.get('gap45'), gap3=g.get('gap3'), half=g['half'])
    return out


def _flat(d, pre=''):
    for k, v in d.items():
        if isinstance(v, dict): yield from _flat(v, f'{pre}{k}_' if pre or k != 'tiers' else 'counting_adds_scored_at_least_')
        else: yield f'{pre}{k}', v


def run(C0):
    import pandas as pd, geopandas as gpd
    S = C0.site_dir('data'); P = C0.proj_crs; NAME = C0.name
    rows = json.load(open(f'{S}/cand.json'))
    cand = pd.concat([pd.read_csv(C0.w(f))[['key', 'x', 'y']] for f in ['cand_ab.csv', 'cand_a2.csv', 'cand_l.csv', 'cand_e.csv', 'cand_p.csv']
                      if os.path.exists(C0.w(f))]).drop_duplicates('key').set_index('key')
    C, outl, AD = table(C0, rows)
    xy = cand.loc[[k.lower() for k in C.key], ['x', 'y']].values; C['x'], C['y'] = xy[:, 0], xy[:, 1]

    bk = gpd.read_file(C0.d('blocks_cmp.gpkg')).to_crs(P)
    g = gpd.sjoin(gpd.GeoDataFrame(C[['key']], geometry=gpd.points_from_xy(C.x, C.y), crs=P), bk[['GEOID20', 'geometry']], how='left', predicate='within')
    C['block_geoid20'] = g.drop_duplicates('key').set_index('key').GEOID20.reindex(C.key).values
    C['spot_id'], C['primary'], C['same_spot_as'] = wl.spots(C, C0.FT)
    C['suggested_action'] = wl.actions(C, C0.FT, C0.county_name)

    bd = pd.read_csv(C0.w('det', 'blocks_luca_fema.csv'), dtype={'GEOID20': str})
    LJ = json.load(open(C0.d('luca_cmp.json'))) if os.path.exists(C0.d('luca_cmp.json')) else {}
    ung = int(LJ.get(NAME, LJ).get('ungeocoded', 0) or 0)      # Census units not yet placed in a block
    bd = wl.block_counts(bd, C)
    br = wl.bridge(bd, C, ung, int(unchecked(AD.d_fp, AD.fe_kind).sum()))

    C, M = add_review(C0, C)
    extra_block_cols = {}
    if M is not None:
        br.update(M.summary())
        br['tiers'] = {str(t): wl.tier(bd, M.counted(t) if t else M.A.iloc[0:0], ung, br['maf']) for t in M.tiers}
        assert br['tiers']['1']['net'] == br['net'] and br['tiers']['1']['adds'] == br['adds']
        extra_block_cols = {k: wl.per_block(v, bd.GEOID20) for k, v in M.block_cols().items()}
    if os.path.exists(C0.w('sweep', 'summary.json')): br['sweep'] = json.load(open(C0.w('sweep', 'summary.json')))
    br['leads'] = dict(fema=int((C.key.str[0] == 'E').sum()), footprint=int((C.key.str[0] == 'B').sum()), lidar=int((C.key.str[0] == 'L').sum()))
    rm = removes(C0, br)
    if rm: br['removes'] = rm
    print(json.dumps(br))

    # ---- CSVs (GEOIDs as text)
    cols = BASE_COLS + (M.cols if M is not None else Occupancy.cols) + SRC_COLS
    O = C.sort_values(['block_geoid20', 'spot_id', 'primary'], ascending=[True, True, False])[cols]
    O.to_csv(f'{S}/candidates.csv', index=False)
    bo = pd.DataFrame(dict(block_geoid20=bd.GEOID20, census_units_aug2026=bd.luca, census_units_2020=bd.hu2020, address_points=bd.nad,
                           points_no_home=bd.points_no_home, homes_at_points=bd.homes_at_points, likely_adds=bd.likely_adds, **extra_block_cols,
                           adds_fema=bd.adds_fema, adds_footprint=bd.adds_footprint, adds_lidar=bd.adds_lidar, likely_homes=bd.likely_homes,
                           net_vs_maf=bd.net_vs_maf, unclear_structures=bd.unclear, unclear_points=bd.unclear_points,
                           footprints_40m2=bd.fp40, fema_residential=bd.fema_res))
    bo = bo[(bo.drop(columns='block_geoid20') != 0).any(axis=1)].sort_values('net_vs_maf', ascending=False)
    bo.to_csv(f'{S}/blocks.csv', index=False)

    # ---- GeoPackage, zipped (the viewer's download allowlist takes zip, not gpkg)
    gp = C0.w(f'{NAME}_luca_review.gpkg')
    if os.path.exists(gp): os.remove(gp)
    gpd.GeoDataFrame(O, geometry=gpd.points_from_xy(O.lon_wgs84, O.lat_wgs84), crs=4326).to_file(gp, layer='candidates', driver='GPKG')
    gpd.GeoDataFrame(outl, crs=P).to_crs(4326).to_file(gp, layer='candidate_outlines', driver='GPKG')
    gpd.GeoDataFrame(bo.merge(bk[['GEOID20', 'geometry']], left_on='block_geoid20', right_on='GEOID20').drop(columns='GEOID20'), crs=P).to_crs(4326).to_file(gp, layer='blocks', driver='GPKG')
    tot = pd.DataFrame([dict(item=k, value=str(v)) for k, v in _flat(br)])
    gpd.GeoDataFrame(tot, geometry=[None] * len(tot), crs=4326).to_file(gp, layer='county_totals', driver='GPKG')
    with zipfile.ZipFile(f'{S}/{NAME}_luca_review.zip', 'w', zipfile.ZIP_DEFLATED) as z:
        z.write(gp, f'{NAME}_luca_review.gpkg')
        z.writestr('README.txt', f'{C0.title}: leads for 2030 LUCA review, from free public data and an AI check of aerial views.\n'
                   'Layers (EPSG:4326): candidates (points, one row per queue entry; primary=1 marks one row per building),\n'
                   'candidate_outlines (FEMA, footprint or lidar polygon), blocks (2020 tabulation blocks with counts; block_geoid20 is text,\n'
                   'joins to TIGER tabblock20 GEOID20), county_totals (the bottom-line numbers on the page).\n'
                   'AI calls are leads, not evidence; nothing has been checked on the ground. No street addresses are included.\n')

    # ---- viewer extras and per-block lists
    xinfo = {r.key.lower(): [r.spot_id, r.block_geoid20 if isinstance(r.block_geoid20, str) else '', r.suggested_action, r.source_id, r.same_spot_as,
                             int(r.primary), r.fema_prim_occ or ''] + (M.xinfo(r) if M is not None and pd.notna(r.add_rank) else []) for r in C.itertuples()}
    json.dump(xinfo, open(f'{S}/xinfo.json', 'w'), separators=(',', ':'))
    bdet = {}
    for r in bo.itertuples():
        ks = C[C.block_geoid20 == r.block_geoid20].sort_values(['primary', 'key'], ascending=[False, True])
        bdet[r.block_geoid20] = dict(maf=int(r.census_units_aug2026), pts=int(r.address_points), nh=int(r.points_no_home), add=int(r.likely_adds),
                                     **({'sc': M.sc(ks)} if M is not None else {}), net=int(r.net_vs_maf), unc=int(r.unclear_structures),
                                     uncp=int(r.unclear_points), k=[[k.lower(), a] for k, a in zip(ks.key, ks.suggested_action)])
    json.dump(bdet, open(f'{S}/bdetail.json', 'w'), separators=(',', ':'))
    sp = f'{S}/summary.json'
    sm = json.load(open(sp)) if os.path.exists(sp) else {}; sm['bridge'] = br
    json.dump(sm, open(sp, 'w'), ensure_ascii=False, indent=1)
    print('rows', len(C), 'spots', C.spot_id.nunique(), 'blocks', len(bo), 'zip', os.path.getsize(f'{S}/{NAME}_luca_review.zip'))
