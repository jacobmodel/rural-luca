"""The checked sample and the AI-check batches. Every parcel flagged by rule A, C or D is checked (weight 1), plus a
random NB (default 400) of the rule B parcels, drawn by area (Palmdale city / unincorporated) in proportion with
seed 7 (weight = parcels / drawn, by area). Keys P0000... are given in a shuffled order (seed 7).
Writes $R/work/sample.csv, batch_all.csv, batch_<k>.csv and keys_<k>.csv (k = 0..N-1, rows k, k+N, ...).
usage: R=out/palmdale_ca python sample.py [N=6] [NB=400]"""
import os, sys
import numpy as np, pandas as pd, geopandas as gpd
R = os.environ.get('R', 'out/palmdale_ca'); U = 32611; SEED = 7
A = list(map(int, sys.argv[1:3])); N = A[0] if A else 6; NB = A[1] if len(A) > 1 else 400
X = pd.read_parquet(R + '/work/leads.parquet').drop(columns='geometry')
XB = X[X.lead == 'B']; nB = len(XB)
draw = pd.concat([g.sample(round(NB * len(g) / nB), random_state=SEED).assign(w=len(g) / round(NB * len(g) / nB)) for _, g in XB.groupby('in_city')])
cert = X[X.lead.isin(['A', 'C', 'D'])]
leads = pd.concat([cert, draw]).groupby('ain').lead.apply(lambda v: ''.join(sorted(set(v))))
s = X.drop_duplicates('ain').set_index('ain').loc[leads.index]
s['leads'] = leads; s['w'] = draw.set_index('ain').w.reindex(s.index).where(~s.index.isin(cert.ain), 1.0).fillna(1.0)
s = s.reset_index().sample(frac=1, random_state=SEED).reset_index(drop=True)
s['key'] = [f'P{i:04d}' for i in range(len(s))]
cols = ['ain', 'leads', 'in_city', 'UseDescription', 'addr_n', 'asr_units', 'house_n', 'bld60_n', 'fema_res', 'lidar_new', 'adu_permits', 'new_permits', 'parea', 'w', 'key']
s[cols].to_csv(R + '/work/sample.csv', index=False)
# panel width in metres as views.py records it (m_per_px x 512): the parcel's bounding square plus 15 m a side, 90-320 m
P = gpd.read_parquet(R + '/data/parcels.parquet').to_crs(U).set_index('AIN')
b = P.loc[s.ain].geometry.bounds.values
h = np.clip(np.maximum(b[:, 2] - b[:, 0], b[:, 3] - b[:, 1]) / 2 + 15, 45, 160)
B = pd.DataFrame(dict(key=s.key, leads=s.leads, area=np.where(s.in_city, 'Palmdale city', 'unincorporated'), use=s.UseDescription,
                      address_points=s.addr_n, assessor_units=s.asr_units, house_size_structures=s.house_n, new_lidar_roofs=s.lidar_new,
                      adu_permits=s.adu_permits, new_home_permits=s.new_permits, parcel_acres=(s.parea / 4046.86).round(2), view_m=np.round(np.round(2 * h / 512, 3) * 512).astype(int)))
B.to_csv(R + '/work/batch_all.csv', index=False)
for k in range(N):
    B.iloc[k::N].to_csv(f'{R}/work/batch_{k}.csv', index=False)
    s.iloc[k::N][['key', 'ain', 'leads']].rename(columns={'leads': 'lead'}).to_csv(f'{R}/work/keys_{k}.csv', index=False)
print(len(s), 'parcels;', s.leads.value_counts().to_dict(), '| B weights', draw.groupby('in_city').w.first().round(3).to_dict())
