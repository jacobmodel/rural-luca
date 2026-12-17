# Build the static site: pack chips into sprite sheets (16 spots x 6 views per webp) and write all map data.
# Reads the pipeline outputs under <out_dir>/data and <out_dir>/work and the review calls (if present):
#   W/sample.csv + W/review.csv (first hand review), W/review_l.csv (lidar review), W/review2/calls.csv,
#   W/aicheck/calls_*.csv (full AI check; used for keys with no earlier call)
# Writes <out_dir>/site/: index.html (from site/index.html, map bounds from the config), data/*.json,
# chips/<n>.webp, base/ (copy of the basemap sheets, if step 15 ran) and stats to W/stats.json.
# The page prose in site/index.html and site/<name>_summary.json is written for Martin County; edit both for
# another county. Serve with: python -m http.server -d <out_dir>/site
import json, os, sys, glob, shutil, math, numpy as np, pandas as pd, geopandas as gpd, shapely
from PIL import Image
from pyproj import Transformer
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'pipeline'))
from rlconfig import load, d, w, ROOT
C = load(); P = C.proj_crs
S = os.path.join(C.OUT, 'site'); os.makedirs(f'{S}/data', exist_ok=True); os.makedirs(f'{S}/chips', exist_ok=True)
CH = w(C, 'chips'); VO = ['naip', 'ortho', 'Fwd', 'Bwd', 'Left', 'Right']
to_ll = Transformer.from_crs(P, 4326, always_xy=True); to_ft = Transformer.from_crs(4326, P, always_xy=True)
cand = pd.concat([pd.read_csv(w(C, f)) for f in ['cand_ab.csv', 'cand_a2.csv', 'cand_l.csv', 'cand_e.csv']]).reset_index(drop=True)
AD = gpd.read_file(w(C, 'addr_scored2.gpkg')); B = gpd.read_file(w(C, 'bldg_scored2.gpkg')); LI = gpd.read_file(w(C, 'lidar_scored.gpkg'))
AM = pd.read_csv(w(C, 'det', 'a_model.csv'), index_col=0); EM = pd.read_csv(w(C, 'det', 'e_scored.csv')).set_index('ekey')
def r1(v): return None if v is None or (isinstance(v, float) and math.isnan(v)) else int(round(v))
# review calls -> candidate keys
RV = {}
if os.path.exists(w(C, 'sample.csv')) and os.path.exists(w(C, 'review.csv')):
    samp = pd.read_csv(w(C, 'sample.csv')); rev = pd.read_csv(w(C, 'review.csv')).set_index('sid')
    for s in samp.itertuples():
        pre = 'a' if s.kind == 'addr_no_fp' else 'b'; cc = cand[cand.key.str[0] == pre]
        dd = np.hypot(cc.x - s.x, cc.y - s.y); i = dd.idxmin()
        if dd[i] < 150: r = rev.loc[s.sid]; RV[cc.key[i]] = dict(call=str(r.call), note='' if pd.isna(r.note) else str(r.note), sid=s.sid)
if os.path.exists(w(C, 'review_l.csv')):
    for r in pd.read_csv(w(C, 'review_l.csv')).itertuples(): RV[r.key] = dict(call=r.call, note=r.note, sid=r.sid)
if os.path.exists(w(C, 'review2', 'calls.csv')):
    for r in pd.read_csv(w(C, 'review2', 'calls.csv')).itertuples():
        if r.key not in RV: RV[r.key] = dict(call=r.call, note=str(r.note) + (f'; model outline: {r.model_outline}' if isinstance(r.model_outline, str) else ''), sid='second AI check')
NS = len(RV)
# the full AI check (step aicheck) is the main call wherever it exists; an earlier call on the same spot is kept as 'first'
FULL = w(C, 'aicheck', 'calls_all.csv')
if os.path.exists(FULL):
    for r in pd.read_csv(FULL).itertuples():
        nt = str(r.note) + (f'; model outline: {r.model_outline}' if isinstance(r.model_outline, str) else '')
        if r.key in RV:
            o = RV[r.key]
            RV[r.key] = dict(call=r.call, note=nt, full=1, samp=1, first={'dwelling': 'home', 'none': 'no building'}.get(o['call'], o['call']),
                             **({'sid': o['sid']} if o.get('sid') and o['sid'] != 'second AI check' else {}))
        else: RV[r.key] = dict(call=r.call, note=nt, full=1)
print('review samples', NS, 'with full AI check', len(RV))
DIRS = ['N', 'NE', 'E', 'SE', 'S', 'SW', 'W', 'NW']
rows = []; per = 16; sheet = None; k = 0
for c in cand.itertuples():
    f = f'{CH}/{c.key}.json'
    if not os.path.exists(f): continue
    m = json.load(open(f)); lon, lat = to_ll.transform(c.x, c.y)
    e = 1e-5; x1, y1 = to_ft.transform(lon + e, lat); x2, y2 = to_ft.transform(lon, lat + e)
    J = np.array([[(x1 - c.x) / e, (x2 - c.x) / e], [(y1 - c.y) / e, (y2 - c.y) / e]])   # d(X,Y)/d(lon,lat)
    if k % per == 0:
        if sheet is not None: sheet.save(f'{S}/chips/{k//per-1}.webp', quality=72)
        sheet = Image.new('RGB', (256 * 6, 256 * per), (42, 38, 35))
    V = {}
    for j, v in enumerate(VO):
        if v not in m['v']: continue
        sheet.paste(Image.open(f'{CH}/{c.key}_{v}.webp').convert('RGB'), (j * 256, (k % per) * 256))
        a = m['v'][v]['aff']; A = np.array([[a[0], a[1]], [a[3], a[4]]]) @ J
        dr = None
        if v not in ('naip', 'ortho'): dr = DIRS[int(((math.degrees(math.atan2(-a[3], -a[4])) + 22.5) % 360) // 45)]
        V[v] = [[round(A[0, 0], 1), round(A[0, 1], 1), round(a[2], 1), round(A[1, 0], 1), round(A[1, 1], 1), round(a[5], 1)], dr]
    t = c.key[0]; i = int(c.key[1:])
    if t == 'a':
        r = AD.loc[i]; info = dict(dfp=r1(r.d_fp), dfe=r1(r.d_fe), fk=r.fe_kind if isinstance(r.fe_kind, str) else None, dli=r1(r.d_li))
        if i in AM.index and AM.loc[i, 'model']: info.update(dmo=r1(AM.loc[i, 'dmo']), ms=round(float(AM.loc[i, 'mscore']), 2), mo=bool(AM.loc[i, 'mo']))
    elif t == 'e':
        r = EM.loc[c.key]; info = dict(area=r1(r.SQMETERS), dfp=r1(r.d_fp), dli=r1(r.d_li), dad=r1(r.d_ad) if r.d_ad < 100 else None, vm=str(r.VAL_METHOD),
                                       ms=round(float(r.mscore), 2) if r.mscore == r.mscore else None, fpx=bool(r.fp), lix=bool(r.lidar))
    elif t == 'b': r = B.loc[i]; info = dict(area=r1(r.area), src={'Microsoft': 'Microsoft ML', 'OpenStreetMap': 'OpenStreetMap'}.get(r.src, str(r.src)), dfp=0, dfe=r1(r.d_fe), dli=r1(r.d_li), dad=r1(r.d_addr) if r.d_addr < 100 else None)
    else: r = LI.loc[i]; info = dict(area=r1(r.area), h=float(r.h), dfp=r1(r.d_fp) if r.d_fp < 100 else None, dfe=r1(r.d_fe) if r.d_fe < 100 else None, dli=0, dad=r1(r.d_ad) if r.d_ad < 100 else None, road=bool(r.on_road))
    info = {a: b for a, b in info.items() if b is not None or a in ('dfp', 'dfe', 'dli', 'ms') or (a == 'dad' and t != 'a')}
    rows.append([c.key, t, round(lon, 6), round(lat, 6), k // per, k % per, V, RV.get(c.key), info]); k += 1
if sheet is not None: sheet.save(f'{S}/chips/{(k-1)//per}.webp', quality=72)
json.dump(rows, open(f'{S}/data/cand.json', 'w'), separators=(',', ':'))
ck = {r[0] for r in rows}
# address points
A4 = AD.to_crs(4326)
cat = np.where(AD.d_fp <= 30, 0, np.where(AD.d_fe <= 30, 1, np.where(AD.d_li <= 30, 2, 3)))  # NaN distance = nothing within search radius
AD['cat'] = cat
json.dump([[round(g.x, 6), round(g.y, 6), int(cc), ('a' + str(i)) if ('a' + str(i)) in ck else None] for i, g, cc in zip(AD.index, A4.geometry, cat)], open(f'{S}/data/addr.json', 'w'), separators=(',', ':'))
def flat(g):
    g = g.simplify(0.000005); p = max(getattr(g, 'geoms', [g]), key=lambda q: q.area)
    return [int(round(v * 1e6)) for xy in p.exterior.coords for v in xy]
kb = pd.read_parquet(d(C, 'buildings.parquet')); KB = gpd.GeoDataFrame(geometry=shapely.from_wkb(kb.geometry), crs=4326)
json.dump([[flat(g), 0, 0] for g in KB.geometry], open(f'{S}/data/fp.json', 'w'), separators=(',', ':'))
FE = gpd.read_file(d(C, 'fema.geojson')).to_crs(4326); occ = [c for c in FE.columns if c.upper() == 'OCC_CLS'][0]
json.dump([[round(g.x if g.geom_type == 'Point' else g.centroid.x, 6), round(g.y if g.geom_type == 'Point' else g.centroid.y, 6), int(o == 'Residential')] for g, o in zip(FE.geometry, FE[occ])], open(f'{S}/data/fema.json', 'w'), separators=(',', ':'))
MB = gpd.read_file(w(C, 'det', 'model_bldg.gpkg')); MB = MB[~MB.on_fp].to_crs(4326)
json.dump([[flat(g), int(round(a)), round(float(sc), 2)] for g, a, sc in zip(MB.geometry, MB.area_m2, MB.score)], open(f'{S}/data/model.json', 'w'), separators=(',', ':'))
lo = LI[LI.lonly].to_crs(4326)
json.dump([[flat(g), int(round(a)), float(h)] for g, a, h in zip(lo.geometry, lo.area, lo.h)], open(f'{S}/data/lidar.json', 'w'), separators=(',', ':'))
bk = gpd.read_file(d(C, 'blocks_cmp.gpkg')); bk = bk[(bk.luca > 0) | (bk.nad > 0) | (bk.fp40 > 0)].copy(); bk['geometry'] = bk.simplify(0.00005)
bc = pd.read_csv(w(C, 'det', 'blocks_luca_fema.csv'), dtype={'GEOID20': str}).set_index('GEOID20').e_conf
BH = w(C, 'aicheck', 'block_homes.csv')
bh = pd.read_csv(BH, dtype={'GEOID20': str}).set_index('GEOID20') if os.path.exists(BH) else pd.DataFrame(columns=['eh', 'eu'])
out = gpd.GeoDataFrame(dict(b=bk.TRACTCE20 + '-' + bk.BLOCKCE20, luca=bk.luca.astype(int), nad=bk.nad.astype(int), fp=bk.fp40.astype(int), fe=bk.fema_res.astype(int), hu=bk.hu2020.astype(int), ec=bk.GEOID20.map(bc).fillna(0).astype(int), eh=bk.GEOID20.map(bh.eh).fillna(0).astype(int), eu=bk.GEOID20.map(bh.eu).fillna(0).astype(int), g=bk.GEOID20), geometry=bk.geometry, crs=4326)
open(f'{S}/data/blocks.json', 'w').write(out.to_json(drop_id=True, to_wgs84=True))
co = gpd.read_file(d(C, 'county.gpkg')).to_crs(4326); co['geometry'] = co.simplify(0.0002)
open(f'{S}/data/county.json', 'w').write(co[['geometry']].to_json(drop_id=True))
if os.path.exists(w(C, 'basemap_index.json')):
    shutil.copy(w(C, 'basemap_index.json'), f'{S}/data/base.json')
    if os.path.exists(f'{S}/base'): shutil.rmtree(f'{S}/base')
    shutil.copytree(w(C, 'basemap'), f'{S}/base')
else:
    json.dump({}, open(f'{S}/data/base.json', 'w'))
sm = C.site.get('summary_json')
if sm: shutil.copy(sm if os.path.isabs(sm) else os.path.join(ROOT, sm), f'{S}/data/summary.json')
html = open(os.path.join(ROOT, 'site', 'index.html')).read()
html = html.replace('__MAP_BOUNDS__', json.dumps(C.site.map_bounds)).replace('__MAX_BOUNDS__', json.dumps(C.site.max_bounds))
open(f'{S}/index.html', 'w').write(html)
st = dict(addr=dict(n=len(AD), cat=[int((cat == i).sum()) for i in range(4)]),
          cand={t: sum(r[1] == t for r in rows) for t in 'able'}, model_only=sum(1 for r in rows if r[8].get('mo')), model_bldg=len(MB), review=NS, checked=len(RV),
          lidar=dict(n=len(LI), matched=int((~LI.lonly).sum()), lonly=int(LI.lonly.sum()), lonly_near_addr=int((LI.lonly & (LI.d_ad <= 30)).sum())),
          bld=dict(n=len(B), noaddr=int((~(B.d_addr <= 30)).sum()), noaddr_li=int(((~(B.d_addr <= 30)) & (B.d_li <= 5)).sum()), noaddr_fe=int(((~(B.d_addr <= 30)) & (B.d_fe <= 15)).sum()), li5=int((B.d_li <= 5).sum())))
json.dump(st, open(w(C, 'stats.json'), 'w'), indent=1); print(json.dumps(st))

# downloadable lists for county review: candidates (one row per queue entry) and counts per census block
from scipy.spatial import cKDTree
bg = gpd.read_file(d(C, 'blocks_cmp.gpkg'))[['GEOID20', 'geometry']].to_crs(P)
cg = gpd.GeoDataFrame(cand, geometry=gpd.points_from_xy(cand.x, cand.y), crs=P)
cg = gpd.sjoin(cg, bg, how='left', predicate='within').drop_duplicates('key').set_index('key')
QN = {'a': 'address point, no footprint within 30 m', 'b': 'footprint, no address point within 30 m', 'l': 'lidar roof on no map',
      'e': 'FEMA residential structure, no address point within 30 m'}
NORM = {'dwelling': 'home', 'none': 'no building'}
out_rows = []
for r in rows:
    k, t, lon, lat = r[0], r[1], r[2], r[3]; I = r[8]; R = r[7] or {}
    if t == 'e': fp, li, mo, fe = I.get('fpx'), I.get('lix'), I.get('ms') is not None, True
    else:
        fp = I.get('dfp') is not None and I['dfp'] <= 30; li = I.get('dli') is not None and I['dli'] <= 30
        mo = I.get('dmo') is not None and I['dmo'] <= 30; fe = I.get('dfe') is not None and I['dfe'] <= 30
    c = NORM.get(R.get('call'), R.get('call')) or 'not checked'
    out_rows.append(dict(key=k.upper(), queue=QN[t], block_geoid20=cg.GEOID20.get(k), lat=lat, lon=lon,
        size_m2=I.get('area'), fema_val_method=I.get('vm', ''), nearest_address_m=('0' if t == 'a' else (I.get('dad') if I.get('dad') is not None else '>100')),
        footprint=int(bool(fp)), fema=int(bool(fe)), lidar=int(bool(li)), model=int(bool(mo)),
        ai_call=c, ai_check=('full' if R.get('full') else 'sample') if R else '', first_call=R.get('first', ''), ai_note=R.get('note', '')))
OD = pd.DataFrame(out_rows)
xy = cand.set_index('key').loc[[k.lower() for k in OD.key], ['x', 'y']].values
par = list(range(len(OD)))
def fnd(a):
    while par[a] != a: par[a] = par[par[a]]; a = par[a]
    return a
for a, b in cKDTree(xy).query_pairs(15 * C.FT): par[fnd(a)] = fnd(b)   # rows within 15 m are the same spot
root = [fnd(a) for a in range(len(OD))]; grp = {}
for i, rt in enumerate(root): grp.setdefault(rt, []).append(OD.key[i])
OD['same_spot_as'] = [';'.join(x for x in grp[rt] if x != OD.key[i]) for i, rt in enumerate(root)]
OD.sort_values(['block_geoid20', 'queue', 'key']).to_csv(f'{S}/data/candidates.csv', index=False)
bd = pd.read_csv(w(C, 'det', 'blocks_luca_fema.csv'), dtype={'GEOID20': str})
bd = bd.merge(bh.reset_index() if len(bh) else pd.DataFrame(columns=['GEOID20', 'eh', 'eu']), on='GEOID20', how='left').fillna({'eh': 0, 'eu': 0})
bo = pd.DataFrame(dict(block_geoid20=bd.GEOID20, census_units_aug2026=bd.luca.astype(int), census_units_2020=bd.hu2020.astype(int), address_points=bd.nad.astype(int),
    footprints_40m2=bd.fp40.astype(int), fema_residential=bd.fema_res.astype(int), fema_no_address=bd.e_all.astype(int), fema_no_address_confirmed=bd.e_conf.astype(int),
    fema_no_address_ai_home=bd.eh.astype(int), fema_no_address_ai_unclear=bd.eu.astype(int)))
bo['points_minus_units'] = bo.address_points - bo.census_units_aug2026
bo['points_plus_ai_homes_minus_units'] = bo.points_minus_units + bo.fema_no_address_ai_home
bo = bo[(bo.census_units_aug2026 > 0) | (bo.address_points > 0) | (bo.fema_residential > 0)].sort_values('points_plus_ai_homes_minus_units', ascending=False)
LJ = d(C, 'luca_cmp.json')   # step luca: Census units not yet placed in a block
ung = int(json.load(open(LJ)).get('ungeocoded', 0) or 0) if os.path.exists(LJ) else 0
tot = {c: int(bo[c].sum()) for c in bo.columns if c != 'block_geoid20'}
tt = dict(tot, block_geoid20='COUNTY TOTAL'); tt['census_units_aug2026'] += ung; tt['points_minus_units'] -= ung; tt['points_plus_ai_homes_minus_units'] -= ung
rowsx = ([dict({c: '' for c in bo.columns}, block_geoid20='UNGEOCODED', census_units_aug2026=ung)] if ung else []) + [tt]
pd.concat([bo, pd.DataFrame(rowsx)], ignore_index=True).to_csv(f'{S}/data/blocks.csv', index=False)
print('candidates.csv', len(OD), 'rows,', len(grp), 'distinct spots; blocks.csv', len(bo), 'blocks')
