"""The checked set and its AI-check batches. Every parcel flagged by rule A, C, D or F is checked (weight 1). Rule B parcels
are all checked when there are NB or fewer; otherwise NB are drawn at random by zone in proportion (seed 7), each
weighted by parcels / drawn in its zone. Keys P0000... are given in a shuffled order (seed 7).
Writes $R/work/sample.csv, batch_all.csv and batch_<k>.csv (about SIZE parcels a batch).
usage: COUNTY=napa python sample.py [SIZE=45] [NB=400]"""
import json, os, sys
import numpy as np, pandas as pd, geopandas as gpd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import p, U, view_box, focus

SEED = 7
A = list(map(int, sys.argv[1:3])); SIZE = A[0] if A else 45; NB = A[1] if len(A) > 1 else 400
X = pd.read_parquet(p('work', 'leads.parquet'))
XB = X[X.lead == 'B']; nB = len(XB)
if nB <= NB: draw = XB.assign(w=1.0)
else: draw = pd.concat([g.sample(round(NB * len(g) / nB), random_state=SEED).assign(w=len(g) / round(NB * len(g) / nB)) for _, g in XB.groupby('zone')])
cert = X[X.lead.isin(['A', 'C', 'D', 'F'])]
leads = pd.concat([cert, draw]).groupby('ain').lead.apply(lambda v: ''.join(sorted(set(v))))
s = X.drop_duplicates('ain').set_index('ain').loc[leads.index]
s['leads'] = leads; s['w'] = draw.set_index('ain').w.reindex(s.index).where(~s.index.isin(cert.ain), 1.0).fillna(1.0)
s = s.reset_index().sample(frac=1, random_state=SEED).reset_index(drop=True)
s['key'] = [f'P{i:04d}' for i in range(len(s))]
if 'fire_n' not in s: s['fire_n'] = 0
cols = ['key', 'ain', 'leads', 'zone', 'UseCd', 'use', 'addr_n', 'fire_n', 'asr_units', 'known', 'house_n', 'bld60_n', 'fema_res', 'lidar_new',
        'adu_permits', 'new_permits', 'year_built', 'parea', 'w']
s[cols].to_csv(p('work', 'sample.csv'), index=False)
P = gpd.read_parquet(p('work', 'parcels_t.parquet')).set_index('ain')
# large parcels: frame the view on their address points (weight 3), FEMA residential and new lidar roofs (2) and
# footprints of 25 m2+ (1), inside the parcel
F = []
c = gpd.read_parquet(p('work', 'cams_p.parquet')); F.append(c[c.known | c.fire].assign(w=3.0))
f = gpd.read_parquet(p('work', 'fema_p.parquet')); F.append(f[f.res].assign(w=2.0))
F.append(gpd.read_parquet(p('work', 'lidar_new.parquet')).assign(w=2.0))
o = gpd.read_parquet(p('work', 'outlines_p.parquet')); F.append(o[o.area_m2 >= 25].assign(w=1.0))
F = pd.concat([x[['ain', 'w', 'geometry']] for x in F]); F = F[F.ain.isin(set(s.ain))]; F['geometry'] = F.geometry.representative_point()
fc = {}
for a, d in F.groupby('ain'):
    q = focus(P.loc[a].geometry, list(zip(d.geometry.x, d.geometry.y)), list(d.w))
    if q: fc[a] = q
json.dump(fc, open(p('work', 'focus.json'), 'w'))
vm = [round(view_box(g, a)[2] - view_box(g, a)[0]) for a, g in zip(s.ain, P.loc[s.ain].geometry)]
B = pd.DataFrame(dict(key=s.key, leads=s.leads, area=s.zone, use=s.use, address_points=s.addr_n, fire_destroyed_points=s.fire_n, assessor_units=s.asr_units,
                      house_size_structures=s.house_n, new_lidar_roofs=s.lidar_new, adu_permits=s.adu_permits, new_home_permits=s.new_permits,
                      parcel_acres=(s.parea / 4046.86).round(2), view_m=vm))
B.to_csv(p('work', 'batch_all.csv'), index=False)
N = max(1, round(len(B) / SIZE))
for k, ix in enumerate(np.array_split(np.arange(len(B)), N)): B.iloc[ix].to_csv(p('work', f'batch_{k}.csv'), index=False)
print(len(s), 'parcels in', N, 'batches;', s.leads.value_counts().to_dict(), '| B drawn', len(draw), 'of', nB)
