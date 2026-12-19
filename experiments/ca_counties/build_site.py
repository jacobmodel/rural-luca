"""Site data for a county pilot page, from the AI calls (work/calls_*.csv, prompts/ai_check_<county>.md):
  site/data/parcels.json   one row per checked parcel, with its call and pointers into the image sheets
  site/data/stats.json     headline figures, block comparison, lead and call counts
  site/data/vec.json       per shown unit: buildings (marked extra dwellings), pins, overlays, permits (from cands_all.json)
  site/data/blocks.json, outline.json, naip.json (map bounds), lyr_*.json (map layers)
  site/sheets/s#.webp      NAIP + lidar views, 16 units a sheet (unit si at y = si * 512)
  site/cvs/c#.webp         county photo, 8 units a sheet (2 x 4 cells of 1024 px)
Shown units: called add or check, or a possible delete. Every flagged parcel is checked, so the estimate is a plain
count (weights are kept for a sampled run). census_le_county: the block's Census count is at most the larger of its
address points and Assessor living units; only adds in such blocks count toward the headline.
usage: COUNTY=napa python build_site.py"""
import glob, json, os, re, sys
import numpy as np, pandas as pd, geopandas as gpd
from PIL import Image
from pyproj import Transformer
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import p, U, view_box

S = p('site'); D = p('site', 'data')
for d in ('data', 'sheets', 'cvs'): os.makedirs(p('site', d), exist_ok=True)
COLS = ['key', 'dwellings', 'known', 'extra', 'extra_type', 'lived_in', 'luca_action', 'gone', 'confidence', 'ids', 'pins', 'label', 'note']


def calls():
    out = []
    for f in sorted(glob.glob(p('work', 'calls_*.csv'))):
        d = pd.read_csv(f, dtype=str, keep_default_na=False)
        d.columns = [c.strip() for c in d.columns]; out.append(d[[c for c in COLS if c in d.columns]])
    c = pd.concat(out).drop_duplicates('key', keep='last')
    for k in ('dwellings', 'known', 'extra', 'lived_in'): c[k] = pd.to_numeric(c[k], errors='coerce').fillna(0).astype(int)
    for k in ('extra_type', 'luca_action', 'gone', 'confidence'): c[k] = c[k].str.strip().str.lower()
    return c.set_index('key')


g = pd.read_csv(p('work', 'sample.csv'), dtype={'ain': str})
C = calls(); miss = sorted(set(g.key) - set(C.index)); print('calls', len(C), 'missing', len(miss), miss[:10])
g = g.drop(columns=['known'], errors='ignore').join(C, on='key')
g.loc[g.luca_action.eq('delete'), 'gone'] = 'yes'
g['luca_action'] = g.luca_action.where(g.luca_action.isin(['add', 'check', 'no action']), 'no action')
g['flag'] = ''
multi = g.extra >= 5; g.loc[multi, 'flag'] = 'multi-unit site'; g.loc[multi, 'luca_action'] = 'check'
g.loc[(g.gone == 'yes') & g.note.str.contains(r'non-?residential|school|church|commercial|park', case=False, na=False), 'gone'] = 'no'
P = gpd.read_parquet(p('work', 'parcels_t.parquet')).set_index('ain')
geo = P.loc[g.ain].geometry.values
pt = gpd.GeoSeries(geo, crs=U).representative_point().to_crs(4326)
g['lat'] = pt.y.round(6).values; g['lon'] = pt.x.round(6).values; g['acres'] = (g.parea / 4046.86).round(2)
# block of each parcel and whether the Census count already covers the county records there
B = gpd.read_parquet(p('work', 'blocks_cmp.parquet'))
j = gpd.sjoin(gpd.GeoDataFrame(geometry=gpd.GeoSeries(geo, crs=U).representative_point().values, crs=U), B, predicate='within')
j = j[~j.index.duplicated()].reindex(range(len(g)))
g['block'] = j.GEOID20.values
# the county side counts fire-destroyed address points too: the Census list may still hold those homes
fz = j.fire if 'fire' in j else 0
g['census_le_county'] = [None if not isinstance(b, str) else bool(l <= max(a, r) + f) for b, l, a, r, f in zip(j.GEOID20, j.luca, j.addr, j.asr_res, fz)]

# overlay vectors and the AI's marked buildings and pins
V = json.load(open(p('work', 'cands_all.json')))
for _, r in g.iterrows():
    v = V.get(r.key)
    if v is None: continue
    ids = {int(x) for x in re.findall(r'\d+', str(r.ids or ''))} & {b['id'] for b in v['b']}
    pl = [[int(float(a)), int(float(b))] for a, b in re.findall(r'(-?[\d.]+)\s+(-?[\d.]+)', str(r.pins or ''))]
    pl = [q for q in pl if 0 <= q[0] < 1024 and 0 <= q[1] < 1024]
    if r.extra > 0 and (ids or pl):
        for b in v['b']: b['c'] = int(b['id'] in ids)
        v['pin'] = pl; v['src'] = 'check'
    else: v['src'] = 'rule'
    v['ai'] = dict(label=str(r.label or '').strip(), why=str(r.note or '').strip())
# candidate lat/lon: the centre of the marked buildings and pins
tl = Transformer.from_crs(U, 4326, always_xy=True); g['clat'] = None; g['clon'] = None
for i, r in g.iterrows():
    v = V.get(r.key)
    if not v or r.luca_action == 'no action': continue
    b = view_box(P.loc[r.ain].geometry, r.ain); s = (b[2] - b[0]) / 1024
    pts = [(np.mean(x['r'][0::2]), np.mean(x['r'][1::2])) for x in v['b'] if x['c']] + [tuple(q) for q in v.get('pin', [])]
    if pts:
        lon, lat = tl.transform(b[0] + np.mean([q[0] for q in pts]) * s, b[3] - np.mean([q[1] for q in pts]) * s)
        g.at[i, 'clat'], g.at[i, 'clon'] = round(lat, 6), round(lon, 6)

# estimate and headline
a = g[g.luca_action == 'add']; lk = a.lived_in >= 4; ps = a.lived_in == 3
est = dict(likely=float((a[lk].extra * a[lk].w).sum()), possible=float((a[ps].extra * a[ps].w).sum()))
est_raw = dict(likely=int(a[lk].extra.sum()), possible=int(a[ps].extra.sum()))
cl = a[a.census_le_county.eq(True)]
head = dict(likely=int(round((cl[cl.lived_in >= 4].extra * cl[cl.lived_in >= 4].w).sum())), possible=int(round((cl[cl.lived_in == 3].extra * cl[cl.lived_in == 3].w).sum())))
X = pd.read_parquet(p('work', 'leads.parquet')); N = X.groupby('lead').ain.nunique().to_dict()
by_lead = {}
for L in 'ABCDF':
    s = g[g.leads.str.contains(L)]
    by_lead[L] = dict(parcels=int(N.get(L, 0)), checked=int(len(s)), add=int((s.luca_action == 'add').sum()), check=int((s.luca_action == 'check').sum()), gone=int((s.gone == 'yes').sum()),
                      likely=int(s[(s.luca_action == 'add') & (s.lived_in >= 4)].extra.sum()), possible=int(s[(s.luca_action == 'add') & (s.lived_in == 3)].extra.sum()))
B['gap'] = B.asr_res - B.luca; B['gap2'] = B[['asr_res', 'addr']].max(axis=1) - B.luca
over = B[B.gap2 > 0]
zt = B.groupby('zone')[[c for c in ['luca', 'addr', 'fire', 'asr_res', 'asr_new'] if c in B]].sum().astype(int)
zones = {z: dict(**zt.loc[z].to_dict(), likely=int(cl[(cl.zone == z) & (cl.lived_in >= 4)].extra.sum()), possible=int(cl[(cl.zone == z) & (cl.lived_in == 3)].extra.sum()),
                 checked=int((g.zone == z).sum()), gone=int(((g.zone == z) & (g.gone == 'yes')).sum())) for z in zt.index}
pa = pd.read_parquet(p('work', 'parcels_t.parquet')); cam = gpd.read_parquet(p('work', 'cams_p.parquet'))
st = dict(n_checked=int(len(g)), n_calls=int(g.dwellings.notna().sum()), leads=N, by_lead=by_lead, est=est, est_raw=est_raw, head=head,
          types=a.groupby('extra_type').extra.sum().astype(int).to_dict(), gone=int((g.gone == 'yes').sum()),
          calls={k: int(v) for k, v in g.luca_action.value_counts().items()},
          conf={k: int(v) for k, v in a.confidence.value_counts().items()},
          blocks=dict(n=int(len(B)), luca=int(B.luca.sum()), addr=int(B.addr.sum()), fire=int(B.fire.sum()) if 'fire' in B else 0, asr=int(B.asr_res.sum()), asr_new=int(B.asr_new.sum()),
                      over_blocks=int(len(over)), over_units=int(over.gap2.sum()), under_blocks=int((B.gap2 < 0).sum()), under_units=int(-B.gap2[B.gap2 < 0].sum()),
                      zones=zones),
          inputs=dict(addr=int(cam.known.sum()), addr_fire=int(cam.fire.sum()), parcels=int(len(pa)), outlines=int(pa.bld_n.sum()),
                      fema_res=int(pd.read_parquet(p('work', 'fema_p.parquet')).res.sum()), lidar=int(len(gpd.read_parquet(p('work', 'lidar_all.parquet')))),
                      permits=int(len(pd.read_parquet(p('work', 'permits_p.parquet'))))),
          lidar_new=int(len(gpd.read_parquet(p('work', 'lidar_new.parquet')))),
          area_sqmi=round(float(gpd.read_file(p('data', 'zones.geojson')).to_crs(U).area.sum() / 2589988.11)),
          lidar_tiles=len(json.load(open(p('data', 'lidar_tiles.json')))) if os.path.exists(p('data', 'lidar_tiles.json')) else None)

# image sheets for the shown units
show = sorted(g[g.luca_action.isin(['add', 'check']) | (g.gone == 'yes')].key); pos = {k: i for i, k in enumerate(show)}
for d in ('sheets', 'cvs'):
    for f in os.listdir(p('site', d)): os.remove(p('site', d, f))
for s0 in range(0, len(show), 16):
    grp = show[s0:s0 + 16]; Sh = Image.new('RGB', (1552, 512 * len(grp)), 'white')
    for i, k in enumerate(grp): Sh.paste(Image.open(p('work', 'views', k + '.webp')).convert('RGB'), (0, 512 * i))
    Sh.save(p('site', 'sheets', f's{s0 // 16}.webp'), quality=80, method=5)
for s0 in range(0, len(show), 8):
    grp = show[s0:s0 + 8]; Sh = Image.new('RGB', (2048, 1024 * ((len(grp) + 1) // 2)))
    for i, k in enumerate(grp): Sh.paste(Image.open(p('work', 'cviews', k + '.webp')).convert('RGB').crop((0, 0, 1024, 1024)), ((i % 2) * 1024, (i // 2) * 1024))
    Sh.save(p('site', 'cvs', f'c{s0 // 8}.webp'), quality=76, method=5)
g['sh'] = g.key.map(lambda k: pos[k] // 16 if k in pos else None); g['si'] = g.key.map(lambda k: pos[k] % 16 if k in pos else None)
g['cs'] = g.key.map(lambda k: pos[k] // 8 if k in pos else None); g['ci'] = g.key.map(lambda k: pos[k] % 8 if k in pos else None)
cols = ['key', 'lat', 'lon', 'clat', 'clon', 'leads', 'zone', 'use', 'addr_n', 'fire_n', 'asr_units', 'house_n', 'lidar_new', 'adu_permits', 'new_permits', 'acres', 'w',
        'dwellings', 'known', 'extra', 'extra_type', 'lived_in', 'luca_action', 'gone', 'confidence', 'note', 'flag', 'block', 'census_le_county', 'sh', 'si', 'cs', 'ci']
rows = g[cols].astype(object).where(g[cols].notna(), None).to_dict('records')
for r in rows:
    for k in ('sh', 'si', 'cs', 'ci'):
        if r[k] is not None: r[k] = int(r[k])
json.dump(rows, open(p('site', 'data', 'parcels.json'), 'w'), separators=(',', ':'))
json.dump({k: V[k] for k in show}, open(p('site', 'data', 'vec.json'), 'w'), separators=(',', ':'))
json.dump(st, open(p('site', 'data', 'stats.json'), 'w'), indent=1)

# map layers
Bg = B.to_crs(4326); Bg['geometry'] = Bg.geometry.simplify(0.00008)
Bg[['GEOID20', 'luca', 'addr', 'asr_res', 'gap2', 'zone', 'geometry']].rename(columns={'GEOID20': 'id', 'gap2': 'gap'}).to_file(p('site', 'data', 'blocks.json'), driver='GeoJSON', COORDINATE_PRECISION=5)
Z = gpd.read_file(p('data', 'zones.geojson')).to_crs(4326); ar = Z.union_all()
gpd.GeoDataFrame({'name': ['pilot area'] + list(Z.zone)}, geometry=[ar.simplify(0.0003)] + [x.simplify(0.0003) for x in Z.geometry], crs=4326).to_file(p('site', 'data', 'outline.json'), driver='GeoJSON', COORDINATE_PRECISION=5)
lo0, la0, lo1, la1 = gpd.read_parquet(p('work', 'cams_p.parquet')).to_crs(4326).total_bounds
json.dump(dict(bounds=[[la0 - .01, lo0 - .01], [la1 + .01, lo1 + .01]]), open(p('site', 'data', 'naip.json'), 'w'))


def enc(geom):
    """Polygon exterior as [lat*1e5, lon*1e5, then deltas] (the page's dec())."""
    q = max(getattr(geom, 'geoms', [geom]), key=lambda z: z.area)
    c = [(round(y * 1e5), round(x * 1e5)) for x, y in q.exterior.coords]; out = list(c[0])
    for (a, b), (a0, b0) in zip(c[1:], c[:-1]): out += [a - a0, b - b0]
    return out


def lyr(name, gdf, simp=0.000005):
    gdf = gdf.to_crs(4326); json.dump([enc(x.simplify(simp)) for x in gdf.geometry if x is not None and not x.is_empty], open(p('site', 'data', f'lyr_{name}.json'), 'w'), separators=(',', ':'))


lyr('pchk', gpd.GeoDataFrame(geometry=geo, crs=U), 0.00001)
lyr('lidar', gpd.read_parquet(p('work', 'lidar_new.parquet')))
lyr('outlines', gpd.read_parquet(p('work', 'outlines_p.parquet')))
pts = lambda gdf: [[round(y, 6), round(x, 6)] for x, y in zip(gdf.to_crs(4326).geometry.x, gdf.to_crs(4326).geometry.y)]
f = gpd.read_parquet(p('work', 'fema_p.parquet')); f = f[f.res]; f['geometry'] = f.geometry.representative_point()
json.dump(pts(f), open(p('site', 'data', 'lyr_fema.json'), 'w'), separators=(',', ':'))
json.dump(pts(cam[cam.known]), open(p('site', 'data', 'lyr_addr.json'), 'w'), separators=(',', ':'))
json.dump(pts(cam[cam.fire]), open(p('site', 'data', 'lyr_addrx.json'), 'w'), separators=(',', ':'))
A = gpd.read_parquet(p('work', 'permits_p.parquet')); A = A[A.geometry.notna() & ~A.geometry.is_empty].drop_duplicates(['ain', 'JURS_TRACKING_ID', 'UNIT_CAT'])
A = A[A.geometry.within(gpd.read_file(p('data', 'area.geojson')).to_crs(U).union_all())].to_crs(4326)
json.dump([[round(q.y, 6), round(q.x, 6), 'c', 'a' if c == 'ADU' else 'n', 2 if co else 1 if bp else 0]
           for q, c, co, bp in zip(A.geometry, A.UNIT_CAT, A.CO_ISSUE_DT1, A.BP_ISSUE_DT1)], open(p('site', 'data', 'lyr_permits.json'), 'w'), separators=(',', ':'))
print(json.dumps({k: st[k] for k in ('n_checked', 'head', 'est_raw', 'calls', 'gone', 'types')}, indent=1)); print('shown', len(show))
