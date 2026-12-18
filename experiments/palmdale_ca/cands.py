"""Per shown unit: buildings on the parcel, which have no address point (rule candidate), vector layers in the view square
(pixel coords of a 1024 px view) and permits on the parcel (EPIC-LA + HCD APR Table A2).
usage: R=out/palmdale_ca python cands.py $R/site/data/parcels.json $R/work/apr_a2_fixed.csv $R/work/cands.json"""
import json, os, sys, re
import numpy as np, pandas as pd, geopandas as gpd
from shapely.geometry import box, Point
U = 32611; R = os.environ.get('R', 'out/palmdale_ca'); PX = 1024
pj, a2, out = sys.argv[1:4]
Q = [p for p in json.load(open(pj)) if p.get('sh') is not None or os.environ.get('ALL')]
smp = pd.read_csv(R + '/work/sample.csv', dtype={'ain': str}).set_index('key')
P = gpd.read_parquet(R + '/data/parcels.parquet').to_crs(U).set_index('AIN')
o = gpd.read_parquet(R + '/work/outlines_p.parquet').to_crs(U)
f = gpd.read_parquet(R + '/work/fema_p.parquet').to_crs(U); f = f[f.res]
c = gpd.read_parquet(R + '/work/cams_p.parquet').to_crs(U)
ln = gpd.read_parquet(R + '/work/lidar_new.parquet').to_crs(U)
pe = gpd.read_parquet(R + '/work/permits_p.parquet')
adu = lambda v: str(v) in ('1', '1.0', 'Y', 'Yes', 'True')
pe = pe[(pe.ACCESSORY_DWELLING_UNIT.map(adu) | pe.JUNIOR_ADU.map(adu) | (pe.NEW_DWELLING_UNITS.fillna(0) > 0))
        & ~pe.STATUS.isin(['Denied', 'Canceled', 'Void', 'Withdrawn'])]
A = pd.read_csv(a2, dtype={'APN': str, 'PRIOR_APN': str})
A['apn'] = A.APN.fillna('').map(lambda s: re.sub(r'\D', '', s)); A['papn'] = A.PRIOR_APN.fillna('').map(lambda s: re.sub(r'\D', '', s))
A = A[A.UNIT_CAT.isin(['ADU', 'SFD', 'MH', 'SFA', '2 to 4'])]
def apr_rows(ain):
    r = A[(A.apn == ain) | (A.papn == ain)]
    L = []
    for (j, tid, cat), g in r.groupby(['JURIS_NAME', 'JURS_TRACKING_ID', 'UNIT_CAT'], dropna=False):
        st = 'completed' if g.CO_ISSUE_DT1.notna().any() else 'permit issued' if g.BP_ISSUE_DT1.notna().any() else 'approved'
        dt = (g.CO_ISSUE_DT1.dropna().max() if st == 'completed' else g.BP_ISSUE_DT1.dropna().max() if st == 'permit issued' else g.ENT_APPROVE_DT1.dropna().max())
        n = int(max(g.NO_OTHER_FORMS_OF_READINESS.max() or 0, g.NO_BUILDING_PERMITS.max() or 0, g.NO_ENTITLEMENTS.max() or 0, 1))
        L.append(dict(src='City of Palmdale' if j == 'PALMDALE' else 'LA County', kind=cat, n=n, status=st, date=str(dt)[:10] if isinstance(dt, str) else None))
    return L
res = {}
for p in Q:
    k = p['key']; ain = smp.loc[k, 'ain']; g = P.loc[[ain]].geometry.iloc[0]
    x0, y0, x1, y1 = g.bounds; cx, cy = (x0 + x1) / 2, (y0 + y1) / 2; h = min(max(x1 - x0, y1 - y0) / 2 + 15, 160); h = max(h, 45)
    b = (cx - h, cy - h, cx + h, cy + h); bx = box(*b); s = PX / (2 * h)
    T = lambda x, y: [round((x - b[0]) * s), round((b[3] - y) * s)]
    ring = lambda q: sum([T(*xy) for xy in list(q.exterior.coords)], []) if q.geom_type == 'Polygon' else ring(max(q.geoms, key=lambda z: z.area))
    O = o.iloc[o.sindex.query(bx)]; F = f.iloc[f.sindex.query(bx)]; C = c.iloc[c.sindex.query(bx)]; LN = ln.iloc[ln.sindex.query(bx)]
    gin = g.buffer(1)
    # buildings on the parcel: 2020 outlines (mostly inside), new lidar roofs, FEMA homes with no outline
    B = []
    for _, r in O.iterrows():
        if r.geometry.intersection(gin).area > .5 * r.geometry.area: B.append(dict(t='outline', g=r.geometry))
    for _, r in LN.iterrows():
        if r.geometry.intersection(gin).area > .5 * r.geometry.area: B.append(dict(t='lidar', g=r.geometry))
    for _, r in F.iterrows():
        if r.geometry.intersection(gin).area > .5 * r.geometry.area and not any(x['g'].intersects(r.geometry) for x in B):
            B.append(dict(t='fema', g=r.geometry))
    cin = C[C.within(gin)]
    for i, x in enumerate(B):
        q = x['g']; x['id'] = i + 1; x['area'] = round(q.area)
        x['fema'] = bool(F.intersects(q).any()); x['addr'] = int(cin.distance(q).lt(3).sum())
        x['lidar'] = x['t'] == 'lidar' or bool(LN.intersects(q).any())
        x['score'] = 2 * x['fema'] + (x['area'] >= 60) + x['lidar'] + (x['area'] >= 25) - 5 * (x['addr'] > 0) - 3 * (x['area'] < 20)
    need = max(int(p.get('extra') or 0), 1)
    pool = sorted([x for x in B if x['addr'] == 0 and x['area'] >= 20], key=lambda x: -x['score'])
    if p.get('addr_n', 0) == 0 and p.get('asr_units', 0) == 0:   # nothing known on the parcel: every home-like building counts
        pool = sorted([x for x in B if x['area'] >= 20], key=lambda x: -x['score'])
    cand = {x['id'] for x in pool[:min(need, 12)] if x['score'] >= 1}
    per = [dict(src='LA County (EPIC-LA)', kind='ADU' if (adu(r.ACCESSORY_DWELLING_UNIT) or adu(r.JUNIOR_ADU)) else 'new home',
                n=int(r.NEW_DWELLING_UNITS) if r.NEW_DWELLING_UNITS == r.NEW_DWELLING_UNITS and r.NEW_DWELLING_UNITS else 1,
                status=('completed' if r.done else str(r.STATUS).lower()),
                date=pd.to_datetime(r.COMPLETE_DATE if r.done and r.COMPLETE_DATE == r.COMPLETE_DATE else r.ISSUANCE_DATE, unit='ms').strftime('%Y-%m-%d') if (r.COMPLETE_DATE == r.COMPLETE_DATE or r.ISSUANCE_DATE == r.ISSUANCE_DATE) else None)
           for _, r in pe[pe.ain == ain].iterrows()]
    res[k] = dict(
        m=round(2 * h), par=ring(g),
        b=[dict(id=x['id'], t=x['t'], r=ring(x['g']), a=x['area'], f=int(x['fema']), ad=x['addr'], l=int(x['lidar']), c=int(x['id'] in cand)) for x in B],
        o=[ring(q) for q in O.geometry if not q.intersection(gin).area > .5 * q.area],
        ln=[ring(q) for q in LN.geometry if not q.intersection(gin).area > .5 * q.area],
        fe=[T(q.x, q.y) for q in F.geometry.representative_point()],
        ad=[T(q.x, q.y) for q in C.geometry],
        pm=per + apr_rows(ain))
    print(k, len(B), sorted(cand), len(res[k]['pm']), flush=True)
json.dump(res, open(out, 'w'), separators=(',', ':'))
