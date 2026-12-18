"""Lead parcels for the Palmdale pilot ($R, default out/palmdale_ca). Needs work/parcels_t.parquet (parcels.py); lidar roofs optional.
A: a building but no address point and no assessor unit on the parcel.
B: more house-size structures than known units (max of address points, assessor units), homes and mobile homes only.
C: a permitted ADU or new home (county permits, unincorporated only) without a matching address point.
D: a 2023 lidar roof (50 m2+) with no 2020 building outline and no FEMA structure, on a residential parcel.
out: work/leads.parquet (one row per parcel and lead type), work/lidar_new.parquet
"""
import glob, json, os
import geopandas as gpd, pandas as pd, numpy as np
from shapely.geometry import shape
U = 32611; R = os.environ.get('R', 'out/palmdale_ca')
P = gpd.read_parquet(R + '/data/parcels.parquet').to_crs(U)[['AIN', 'geometry']].rename(columns={'AIN': 'ain'})
T = pd.read_parquet(R + '/work/parcels_t.parquet').drop(columns='geometry')
P = P.merge(T, on='ain'); P['known'] = P[['addr_n', 'asr_units']].max(axis=1)
pl = gpd.read_file(f'zip://{R}/dl/place06.zip').to_crs(U); city = pl[pl.NAME == 'Palmdale'].geometry.iloc[0]
P['in_city'] = P.geometry.representative_point().within(city)
f = gpd.read_parquet(R + '/work/fema_p.parquet'); o = gpd.read_parquet(R + '/work/outlines_p.parquet')
hl = f[f.res & (f.SQMETERS >= 60)]; hl = hl[hl.index.isin(gpd.sjoin(hl, o[['geometry']], predicate='intersects').index)]
P = P.merge(hl.groupby('ain').size().rename('house_n'), left_on='ain', right_index=True, how='left'); P['house_n'] = P.house_n.fillna(0).astype(int)

# lidar roofs new since the 2020 outlines
rows = []
for fn in glob.glob(R + '/data/lidar_w*.jsonl'):
    for l in open(fn):
        r = json.loads(l); rows += [dict(a=b['a'], h=b['h'], geometry=shape(b['g'])) for b in r['b']]
L = gpd.GeoDataFrame(rows, geometry='geometry', crs=U) if rows else gpd.GeoDataFrame(columns=['a', 'h', 'geometry'], geometry='geometry', crs=U)
allo = gpd.read_parquet(R + '/data/outlines.parquet').to_crs(U)  # incl. solar arrays
if len(L):
    L = L[~L.index.isin(gpd.sjoin(L, allo[['geometry']].assign(geometry=allo.buffer(2)), predicate='intersects').index)]
    L = L[~L.index.isin(gpd.sjoin(L, f[['geometry']].assign(geometry=f.buffer(5)), predicate='intersects').index)]
    L = L[L.a >= 50]
    L = gpd.sjoin(L, P[['ain', 'geometry']], predicate='intersects', how='left'); L = L[~L.index.duplicated()].drop(columns='index_right')
    L.to_parquet(R + '/work/lidar_new.parquet')
P = P.merge(L.groupby('ain').size().rename('lidar_new') if len(L) else pd.Series(dtype=int, name='lidar_new'), left_on='ain', right_index=True, how='left')
P['lidar_new'] = P.lidar_new.fillna(0).astype(int)

home_use = P.UseType.isin(['Residential', 'Irrigated Farm']) | P.UseDescription.isin(['Desert', 'Single', 'Mobile Homes', 'Two Units'])
pm = gpd.read_parquet(R + '/work/permits_p.parquet'); d = pm[pm.dwell & pm.done]
adu = d[d.ACCESSORY_DWELLING_UNIT.eq(1) | d.JUNIOR_ADU.eq('1')].groupby('ain').size().rename('adu_permits')
P = P.merge(adu, left_on='ain', right_index=True, how='left'); P['adu_permits'] = P.adu_permits.fillna(0).astype(int)
newd = d[~(d.ACCESSORY_DWELLING_UNIT.eq(1) | d.JUNIOR_ADU.eq('1'))].groupby('ain').size().rename('new_permits')
P = P.merge(newd, left_on='ain', right_index=True, how='left'); P['new_permits'] = P.new_permits.fillna(0).astype(int)

L_ = []
A = P[(P.known == 0) & ((P.house_n > 0) | (P.bld60_n > 0) | (P.lidar_new > 0))]; L_.append(A.assign(lead='A'))
B = P[home_use & (P.known >= 1) & (P.house_n > P.known)]; L_.append(B.assign(lead='B'))
C = P[((P.adu_permits > 0) & (P.addr_n < 1 + P.adu_permits)) | ((P.new_permits > 0) & (P.addr_n == 0))]; L_.append(C.assign(lead='C'))
D = P[home_use & (P.lidar_new > 0) & (P.known >= 1)]; L_.append(D.assign(lead='D'))
X = pd.concat(L_); X.to_parquet(R + '/work/leads.parquet')
print(X.groupby(['lead', 'in_city']).size().unstack(fill_value=0))
print('parcels with any lead', X.ain.nunique(), '| lidar new roofs', len(L))
