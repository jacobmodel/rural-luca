# LUCA review exports and the page's bottom-line numbers, all from one computation (run.sh step 'exports', after 'site').
# Reads the built site's data/cand.json (queue rows with AI calls) plus the source layers for their IDs and attributes.
# Writes into <out_dir>/site/data: candidates.csv (one row per queue entry, with spot_id, primary, suggested_action and
# source IDs), blocks.csv (one row per 2020 block with any count), <name>_luca_review.zip (GeoPackage, EPSG:4326),
# xinfo.json (per-candidate extras for the viewer), bdetail.json (per-block candidate lists), and 'bridge' in summary.json.
# Street addresses are never written.
import json, os, sys, zipfile, math
import numpy as np, pandas as pd, geopandas as gpd, shapely
from scipy.spatial import cKDTree
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'pipeline'))
from rlconfig import load, d, w

C0 = load(); S = os.path.join(C0.OUT, 'site'); FT = C0.FT; P = C0.proj_crs; NAME = C0.name
rows = json.load(open(f'{S}/data/cand.json'))
cand = pd.concat([pd.read_csv(w(C0, f))[['key', 'x', 'y']] for f in ['cand_ab.csv', 'cand_a2.csv', 'cand_l.csv', 'cand_e.csv', 'cand_p.csv'] if os.path.exists(w(C0, f))]).drop_duplicates('key').set_index('key')
HOME = {'home', 'likely home', 'dwelling'}; NOHOME = {'no building', 'non-home', 'none'}
NORM = {'dwelling': 'home', 'none': 'no building'}

# ---- source attributes
es = pd.read_csv(w(C0, 'det', 'e_scored.csv')).set_index('ekey')
FE = gpd.read_file(d(C0, 'fema.geojson')); FE['BUILD_ID'] = FE.BUILD_ID.astype(str); FEa = FE.drop(columns='geometry').set_index('BUILD_ID')
FEpoly = gpd.read_file(w(C0, 'det', 'fema_noaddr.gpkg')); FEpoly['BUILD_ID'] = FEpoly.BUILD_ID.astype(str); FEpoly = FEpoly.set_index('BUILD_ID')
AD = gpd.read_file(w(C0, 'addr_scored2.gpkg'))
adp = pd.read_parquet(d(C0, 'addresses.parquet'), columns=['id', 'sources']).set_index('id')
nad_uuid = {i: next((s.get('record_id') for s in src if s.get('dataset') == 'National Address Database'), None) for i, src in adp.sources.items()}
B = gpd.read_file(w(C0, 'bldg_scored2.gpkg'))
LI = gpd.read_file(w(C0, 'lidar_scored.gpkg')).to_crs(P)
def lidar_id(g):
    c = g.centroid; return f'LIDAR-{int(round(c.x / 10)) * 10}-{int(round(c.y / 10)) * 10}'   # centroid on a 10-unit grid in proj_crs: stable across reruns

QN = {'a': 'Address point, no footprint within 30 m', 'b': 'Footprint, no address point within 30 m',
      'l': 'Lidar roof on no map, no address point within 30 m', 'e': 'FEMA residential structure, no address point within 30 m',
      'p': 'Address point at a footprint, nearest FEMA structure within 30 m not residential (or none)'}
recs = []; outl = []
for r in rows:
    k, t, lon, lat = r[0], r[1], r[2], r[3]; R = r[7] or {}; I = r[8]; i = int(k[1:]) if t != 'e' else None
    call = NORM.get(R.get('call'), R.get('call')) or 'not checked'
    rec = dict(key=k.upper(), queue=QN[t], lat_wgs84=lat, lon_wgs84=lon, size_m2=I.get('area'),
               nearest_address_m=(0 if t in ('a', 'p') else (I.get('dad') if I.get('dad') is not None else '>100')),
               ai_call=call, ai_check=('full' if R.get('full') else 'sample') if R else '', first_call=R.get('first', ''), ai_note=R.get('note', ''),
               fema_build_id='', fema_occ_cls='', fema_prim_occ='', fema_sec_occ='', fema_outbldg='', fema_height_m='', fema_image_date='', fema_val_method='',
               overture_building_id='', footprint_source='', overture_address_id='', nad_uuid='', lidar_roof_id='',
               nearest_fema_class_30m=(AD.loc[i, 'fe_kind'] if isinstance(AD.loc[i, 'fe_kind'], str) else 'none') if t in ('a', 'p') else '')
    if t == 'e':
        bid = str(es.loc[k, 'key'])[1:]; a = FEa.loc[bid]
        rec.update(source_id='FEMA ' + bid, fema_build_id=bid, fema_occ_cls=a.OCC_CLS, fema_prim_occ=a.PRIM_OCC, fema_sec_occ=a.SEC_OCC or '',
                   fema_outbldg=a.OUTBLDG or '', fema_height_m=a.HEIGHT, fema_image_date=str(pd.to_datetime(a.IMAGE_DATE, unit='ms').date()) if pd.notna(a.IMAGE_DATE) else '',
                   fema_val_method=a.VAL_METHOD)
        if bid in FEpoly.index: outl.append(dict(key=k.upper(), outline='FEMA structure', geometry=FEpoly.loc[bid, 'geometry']))
    elif t in ('a', 'p'):
        aid = AD.loc[i, 'id']; rec.update(source_id='Overture address ' + aid, overture_address_id=aid, nad_uuid=nad_uuid.get(aid) or '')
    elif t == 'b':
        b = B.loc[i]; rec.update(source_id='Overture building ' + b.id, overture_building_id=b.id, footprint_source=b.src)
        outl.append(dict(key=k.upper(), outline='Footprint', geometry=gpd.GeoSeries([b.geometry], crs=B.crs).to_crs(P).iloc[0]))
    else:
        g = LI.loc[i, 'geometry']; lid = lidar_id(g); rec.update(source_id=lid, lidar_roof_id=lid)
        outl.append(dict(key=k.upper(), outline='Lidar roof', geometry=g))
    recs.append(rec)
C = pd.DataFrame(recs)
xy = cand.loc[[k.lower() for k in C.key], ['x', 'y']].values
C['x'], C['y'] = xy[:, 0], xy[:, 1]

# ---- blocks
bk = gpd.read_file(d(C0, 'blocks_cmp.gpkg')).to_crs(P)
g = gpd.sjoin(gpd.GeoDataFrame(C[['key']], geometry=gpd.points_from_xy(C.x, C.y), crs=P), bk[['GEOID20', 'geometry']], how='left', predicate='within')
C['block_geoid20'] = g.drop_duplicates('key').set_index('key').GEOID20.reindex(C.key).values

# ---- one building, one spot: e/b/l rows within 15 m are the same spot; primary row by e > b > l
q = C.key.str[0].str.lower(); S3 = C[q.isin(['e', 'b', 'l'])].index.values
par = {i: i for i in S3}
def fnd(a):
    while par[a] != a: par[a] = par[par[a]]; a = par[a]
    return a
for a, b2 in cKDTree(C.loc[S3, ['x', 'y']].values).query_pairs(15 * FT): par[fnd(S3[a])] = fnd(S3[b2])
PR = {'e': 0, 'b': 1, 'l': 2}
grp = {}
for i in S3: grp.setdefault(fnd(i), []).append(i)
C['spot_id'] = ''; C['primary'] = 1; C['same_spot_as'] = ''
for n, (rt, mem) in enumerate(sorted(grp.items(), key=lambda kv: min(C.key[j] for j in kv[1]))):
    mem = sorted(mem, key=lambda j: (PR[C.key[j][0].lower()], C.ai_check[j] != 'full', C.key[j]))
    sid = 'S' + C.key[mem[0]]
    for j in mem:
        C.loc[j, 'spot_id'] = sid; C.loc[j, 'primary'] = int(j == mem[0]); C.loc[j, 'same_spot_as'] = ';'.join(C.key[m] for m in mem if m != j)
A_ = C[q.isin(['a', 'p'])].index
C.loc[A_, 'spot_id'] = 'S' + C.key[A_]
# ---- suggested action
prim_home = C[(q.isin(['e', 'b', 'l'])) & (C.primary == 1) & C.ai_call.isin(['home', 'likely home'])]
tree = cKDTree(prim_home[['x', 'y']].values) if len(prim_home) else None
act = []
for j, r in C.iterrows():
    t = r.key[0].lower(); c = r.ai_call
    if t in 'ebl':
        if not r.primary: a = f'Same building as {r.spot_id[1:]}: see that row'
        elif c in ('home', 'likely home'): a = 'Possible add: home with no address point'
        elif c == 'unclear': a = 'Look closer: unclear'
        elif c == 'not checked': a = 'Not checked'
        else: a = 'No MAF action: not a home'
    else:
        if c in ('home', 'likely home'): a = 'No MAF action: address has a home'
        elif c == 'unclear': a = 'Look closer: unclear'
        else:
            dd, ii = tree.query([r.x, r.y]) if tree is not None and (t == 'a' or c == 'no building') else (1e9, None)   # a p point sits at a building: no move
            if dd <= 100 * FT: a = f'Check E911 point: probably belongs to {prim_home.key.iloc[ii]}, {int(round(dd / FT))} m away'
            elif c == 'no building': a = 'Check E911 point: no building (possible delete if on the MAF)'
            else: a = 'Check E911 point: not a home (possible delete if on the MAF)'
    act.append(a)
C['suggested_action'] = act
# a home whose E911 point sits off the house has an address already: point move, not an add
import re as _re
for j, a in C.suggested_action.items():
    m = _re.search(r'probably belongs to (\w+)', a)
    if m:
        h = C.index[C.key == m.group(1)][0]
        if C.suggested_action[h].startswith('Possible add'): C.loc[h, 'suggested_action'] = f'Move E911 point: {C.key[j]} probably belongs here'
        elif C.suggested_action[h].startswith('Move E911 point'): C.loc[h, 'suggested_action'] += f' (also {C.key[j]})'

# rows outside the county's 2020 blocks (lidar roofs and footprints just over a county or state line) are not this county's MAF actions
out = C.block_geoid20.isna()
C.loc[out, 'suggested_action'] = f'Outside {C0.county_name}: no action here'

# ---- bridge (bottom line) and per-block numbers, one computation
bd = pd.read_csv(w(C0, 'det', 'blocks_luca_fema.csv'), dtype={'GEOID20': str})
LJ = json.load(open(d(C0, 'luca_cmp.json'))) if os.path.exists(d(C0, 'luca_cmp.json')) else {}
LJ = LJ.get(NAME, LJ)   # step luca writes {name: {...}}
UNG = int(LJ.get('ungeocoded', 0) or 0)   # Census units not yet placed in a block
adds = C[C.suggested_action.str.startswith('Possible add')]; ptsno = C[C.suggested_action.str.startswith('Check E911') & ~C.suggested_action.str.contains('probably belongs')]
unc_all = C[(C.primary == 1) & (C.ai_call == 'unclear')]
unc = unc_all[unc_all.key.str[0].isin(['E', 'B', 'L'])]; uncp = unc_all[unc_all.key.str[0].isin(['A', 'P'])]
cnt = lambda df: df.groupby('block_geoid20').size()
bd['likely_adds'] = bd.GEOID20.map(cnt(adds)).fillna(0).astype(int)
bd['points_no_home'] = bd.GEOID20.map(cnt(ptsno)).fillna(0).astype(int)
bd['unclear'] = bd.GEOID20.map(cnt(unc)).fillna(0).astype(int)
bd['unclear_points'] = bd.GEOID20.map(cnt(uncp)).fillna(0).astype(int)
for qq, nm in [('e', 'fema'), ('b', 'footprint'), ('l', 'lidar')]:
    bd[f'adds_{nm}'] = bd.GEOID20.map(cnt(adds[adds.key.str[0] == qq.upper()])).fillna(0).astype(int)
bd['homes_at_points'] = bd.nad - bd.points_no_home
bd['likely_homes'] = bd.homes_at_points + bd.likely_adds
bd['net_vs_maf'] = bd.likely_homes - bd.luca
mis = C.suggested_action.str.startswith('Move E911 point').sum(); mis_pts = C.suggested_action.str.contains('probably belongs to').sum()
over = bd[bd.net_vs_maf < 0]
br = dict(maf=int(bd.luca.sum()) + UNG, ungeocoded=UNG, points=int(bd.nad.sum()), points_no_home=int(bd.points_no_home.sum()),
          homes_at_points=int(bd.homes_at_points.sum()), adds=int(bd.likely_adds.sum()),
          adds_fema=int(bd.adds_fema.sum()), adds_footprint=int(bd.adds_footprint.sum()), adds_lidar=int(bd.adds_lidar.sum()),
          likely_homes=int(bd.likely_homes.sum()), net=int(bd.net_vs_maf.sum()) - UNG,
          unclear=int(len(unc[unc.block_geoid20.notna()])), unclear_spots=int(len(unc)), unclear_points=int(len(uncp[uncp.block_geoid20.notna()])), misplaced=int(mis), misplaced_points=int(mis_pts),
          maf_higher_blocks=int(len(over)), maf_higher_units=int(-over.net_vs_maf.sum()),
          nobuilding=int((ptsno.ai_call == 'no building').sum()), nonhome=int((ptsno.ai_call == 'non-home').sum()),
          spots=int(C.spot_id.nunique()), rows=int(len(C)),
          notchecked=int(((C.primary == 1) & (C.ai_call == 'not checked')).sum()))
br['net_pct'] = round(100 * br['net'] / br['maf'])
br['outside'] = int((out & (C.primary == 1)).sum()); br['outside_homes'] = int((out & (C.primary == 1) & C.ai_call.isin(['home', 'likely home'])).sum())
br['nonhome_spots'] = int((C.suggested_action == 'No MAF action: not a home').sum())
pi = ptsno[ptsno.block_geoid20.notna()]
br['points_no_home_nofp'] = int((pi.key.str[0] == 'A').sum()); br['points_no_home_atbldg'] = int((pi.key.str[0] == 'P').sum())
P_ = C[C.key.str[0] == 'P']; br['p_checked'] = int(len(P_)); br['p_home'] = int(P_.ai_call.isin(['home', 'likely home']).sum())
br['unchecked_points'] = int(((AD.d_fp <= 30) & (AD.fe_kind == 'Residential')).sum())   # taken as homes without an AI check
# ---- review order for possible adds (occupancy check of the sharper views), if it has been run
RK = w(C0, 'aicheck', 'ranked_adds.csv')   # pipeline/s18_adds.py rank
OCC = ['add_rank', 'occupancy_score', 'occupancy_type', 'occupancy_cues', 'occupancy_concern']
if os.path.exists(RK):
    rk = pd.read_csv(RK, dtype={'occupancy_cues': str, 'occupancy_concern': str}); rk['key'] = rk.key.str.upper()
    C = C.drop(columns=[c for c in OCC if c in C.columns]).merge(rk[['key'] + OCC], on='key', how='left')
    ad_ = C.suggested_action.str.startswith('Possible add')
    assert C.loc[ad_, 'add_rank'].notna().all(), 'a possible add has no rank'
    C.loc[~ad_, OCC] = np.nan
    C['add_rank'] = C.add_rank.astype('Int64'); C['occupancy_score'] = C.occupancy_score.astype('Int64')
    br['add_scores'] = {str(k): int(v) for k, v in C.loc[ad_, 'occupancy_score'].astype(int).value_counts().sort_index(ascending=False).items()}
else:
    for c in OCC: C[c] = np.nan
print(json.dumps(br))

# ---- write CSVs (GEOIDs as text: the .csvt sidecars tell GDAL/QGIS the column types)
cols = ['key', 'spot_id', 'primary', 'suggested_action', 'queue', 'block_geoid20', 'lat_wgs84', 'lon_wgs84', 'ai_call', 'ai_check', 'first_call', 'ai_note',
        'add_rank', 'occupancy_score', 'occupancy_type', 'occupancy_cues', 'occupancy_concern', 'size_m2', 'nearest_address_m', 'source_id', 'fema_build_id', 'fema_occ_cls', 'fema_prim_occ', 'fema_sec_occ', 'fema_outbldg', 'fema_height_m',
        'fema_image_date', 'fema_val_method', 'overture_building_id', 'footprint_source', 'overture_address_id', 'nad_uuid', 'nearest_fema_class_30m', 'lidar_roof_id', 'same_spot_as']
O = C.sort_values(['block_geoid20', 'spot_id', 'primary'], ascending=[True, True, False])[cols]
O.to_csv(f'{S}/data/candidates.csv', index=False)
bo = pd.DataFrame(dict(block_geoid20=bd.GEOID20, census_units_aug2026=bd.luca, census_units_2020=bd.hu2020, address_points=bd.nad,
     points_no_home=bd.points_no_home, homes_at_points=bd.homes_at_points, likely_adds=bd.likely_adds, adds_fema=bd.adds_fema,
     adds_footprint=bd.adds_footprint, adds_lidar=bd.adds_lidar, likely_homes=bd.likely_homes, net_vs_maf=bd.net_vs_maf, unclear_structures=bd.unclear, unclear_points=bd.unclear_points,
     footprints_40m2=bd.fp40, fema_residential=bd.fema_res))
bo = bo[(bo.drop(columns='block_geoid20') != 0).any(axis=1)].sort_values('net_vs_maf', ascending=False)
bo.to_csv(f'{S}/data/blocks.csv', index=False)
# ---- GeoPackage, zipped (the viewer's download allowlist takes zip, not gpkg)
gp = w(C0, f'{NAME}_luca_review.gpkg')
if os.path.exists(gp): os.remove(gp)
gpd.GeoDataFrame(O, geometry=gpd.points_from_xy(O.lon_wgs84, O.lat_wgs84), crs=4326).to_file(gp, layer='candidates', driver='GPKG')
gpd.GeoDataFrame(outl, crs=P).to_crs(4326).to_file(gp, layer='candidate_outlines', driver='GPKG')
gpd.GeoDataFrame(bo.merge(bk[['GEOID20', 'geometry']], left_on='block_geoid20', right_on='GEOID20').drop(columns='GEOID20'), crs=P).to_crs(4326).to_file(gp, layer='blocks', driver='GPKG')
tot = pd.DataFrame([dict(item=k, value=v) for k, v in br.items()])
gpd.GeoDataFrame(tot, geometry=[None] * len(tot), crs=4326).to_file(gp, layer='county_totals', driver='GPKG')
with zipfile.ZipFile(f'{S}/data/{NAME}_luca_review.zip', 'w', zipfile.ZIP_DEFLATED) as z:
    z.write(gp, f'{NAME}_luca_review.gpkg')
    z.writestr('README.txt', f'{C0.title}: leads for 2030 LUCA review, from free public data and an AI check of aerial views.\n'
               'Layers (EPSG:4326): candidates (points, one row per queue entry; primary=1 marks one row per building),\n'
               'candidate_outlines (FEMA, footprint or lidar polygon), blocks (2020 tabulation blocks with counts; block_geoid20 is text,\n'
               'joins to TIGER tabblock20 GEOID20), county_totals (the bottom-line numbers on the page).\n'
               'AI calls are leads, not evidence; nothing has been checked on the ground. No street addresses are included.\n')
# ---- viewer extras and per-block lists
xinfo = {r.key.lower(): [r.spot_id, r.block_geoid20 if isinstance(r.block_geoid20, str) else '', r.suggested_action, r.source_id, r.same_spot_as, int(r.primary), r.fema_prim_occ or '']
         + ([int(r.add_rank), int(r.occupancy_score), r.occupancy_type, r.occupancy_cues if isinstance(r.occupancy_cues, str) else '', r.occupancy_concern if isinstance(r.occupancy_concern, str) else ''] if pd.notna(r.add_rank) else []) for r in C.itertuples()}
json.dump(xinfo, open(f'{S}/data/xinfo.json', 'w'), separators=(',', ':'))
bdet = {}
for r in bo.itertuples():
    ks = C[C.block_geoid20 == r.block_geoid20].sort_values(['primary', 'key'], ascending=[False, True])
    bdet[r.block_geoid20] = dict(maf=int(r.census_units_aug2026), pts=int(r.address_points), nh=int(r.points_no_home), add=int(r.likely_adds),
                                 net=int(r.net_vs_maf), unc=int(r.unclear_structures), uncp=int(r.unclear_points), k=[[k.lower(), a] for k, a in zip(ks.key, ks.suggested_action)])
json.dump(bdet, open(f'{S}/data/bdetail.json', 'w'), separators=(',', ':'))
sm = json.load(open(f'{S}/data/summary.json')); sm['bridge'] = br
json.dump(sm, open(f'{S}/data/summary.json', 'w'), ensure_ascii=False, indent=1)
print('rows', len(C), 'spots', C.spot_id.nunique(), 'blocks', len(bo), 'zip', os.path.getsize(f'{S}/data/{NAME}_luca_review.zip'))
