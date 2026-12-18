"""Per checked parcel: the buildings on it (footprints, new lidar roofs, FEMA residential structures with
neither), numbered for the AI check, with a rule guess at the extra dwelling; and the vector layers in the view
square, as pixel coordinates of a 1024 px view; and the state-reported permits on the parcel.
Writes $R/work/cands_all.json.
usage: COUNTY=napa python cands.py"""
import json, os, sys
import pandas as pd, geopandas as gpd
from shapely.geometry import box
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import p, U, CFG, view_box

PX = 1024
smp = pd.read_csv(p('work', 'sample.csv'), dtype={'ain': str})
P = gpd.read_parquet(p('work', 'parcels_t.parquet')).set_index('ain')
o = gpd.read_parquet(p('work', 'outlines_p.parquet'))
f = gpd.read_parquet(p('work', 'fema_p.parquet')); f = f[f.res]
c = gpd.read_parquet(p('work', 'cams_p.parquet')); cx = c[c.fire]; c = c[c.known]
ln = gpd.read_parquet(p('work', 'lidar_new.parquet'))
A = gpd.read_parquet(p('work', 'permits_p.parquet'))
KIND = {'ADU': 'ADU', 'SFD': 'new home', 'SFA': 'new home', 'MH': 'mobile home', '2 to 4': '2 to 4 units'}


def apr_rows(ain):
    L = []
    for (tid, cat), g in A[A.ain == ain].groupby(['JURS_TRACKING_ID', 'UNIT_CAT'], dropna=False):
        co, bp, en = (sorted(x for x in g[col] if x) for col in ('CO_ISSUE_DT1', 'BP_ISSUE_DT1', 'ENT_APPROVE_DT1'))
        st, dt = ('completed', co[-1]) if co else ('permit issued', bp[-1]) if bp else ('approved', en[-1] if en else None)
        L.append(dict(src=CFG['name'] + ' County (state report)', kind=KIND.get(cat, cat), status=st, date=(dt or '')[:10] or None))
    return L


res = {}
for _, r0 in smp.iterrows():
    k, ain = r0.key, r0.ain; g = P.loc[ain].geometry
    b = view_box(g, ain); bx = box(*b); s = PX / (b[2] - b[0])
    T = lambda x, y: [round((x - b[0]) * s), round((b[3] - y) * s)]
    ring = lambda q: sum([T(*xy) for xy in list(q.exterior.coords)], []) if q.geom_type == 'Polygon' else ring(max(q.geoms, key=lambda z: z.area))
    O = o.iloc[o.sindex.query(bx)]; F = f.iloc[f.sindex.query(bx)]; C = c.iloc[c.sindex.query(bx)]; LN = ln.iloc[ln.sindex.query(bx)]
    gin = g.buffer(1); B = []
    for q in O.geometry:
        if q.intersection(gin).area > .5 * q.area: B.append(dict(t='outline', g=q))
    for q in LN.geometry:
        if q.intersection(gin).area > .5 * q.area: B.append(dict(t='lidar', g=q))
    for q in F.geometry:
        if q.intersection(gin).area > .5 * q.area and not any(x['g'].intersects(q) for x in B): B.append(dict(t='fema', g=q))
    cin = C[C.within(gin)]
    for i, x in enumerate(B):
        q = x['g']; x['id'] = i + 1; x['area'] = round(q.area)
        x['fema'] = bool(F.intersects(q).any()); x['addr'] = int(cin.distance(q).lt(3).sum())
        x['lidar'] = x['t'] == 'lidar' or bool(LN.intersects(q).any())
        x['score'] = 2 * x['fema'] + (x['area'] >= 60) + x['lidar'] + (x['area'] >= 25) - 5 * (x['addr'] > 0) - 3 * (x['area'] < 20)
    pool = sorted([x for x in B if x['addr'] == 0 and x['area'] >= 20], key=lambda x: -x['score'])
    if r0.addr_n == 0 and r0.asr_units == 0: pool = sorted([x for x in B if x['area'] >= 20], key=lambda x: -x['score'])
    cand = {x['id'] for x in pool[:12] if x['score'] >= 2}
    res[k] = dict(m=round(b[2] - b[0]), par=ring(g),
                  b=[dict(id=x['id'], t=x['t'], r=ring(x['g']), a=x['area'], f=int(x['fema']), ad=x['addr'], l=int(x['lidar']), c=int(x['id'] in cand)) for x in B],
                  o=[ring(q) for q in O.geometry if not q.intersection(gin).area > .5 * q.area],
                  ln=[ring(q) for q in LN.geometry if not q.intersection(gin).area > .5 * q.area],
                  fe=[T(q.x, q.y) for q in F.geometry.representative_point()],
                  ad=[T(q.x, q.y) for q in C.geometry], ax=[T(q.x, q.y) for q in cx.geometry.iloc[cx.sindex.query(bx)]], pm=apr_rows(ain))
json.dump(res, open(p('work', 'cands_all.json'), 'w'), separators=(',', ':'))
print(len(res), 'parcels;', sum(len(v['b']) for v in res.values()), 'buildings numbered;', sum(bool(v['pm']) for v in res.values()), 'with permits')
