# Step 7. Compare LUCA block address counts with 2020 Census housing units, address points (NAD via Overture),
# footprints 40 m2+ and FEMA residential structures, block by block.
# (Martin part of the pilot's luca_cmp.py; the McDowell part, which used field-survey data, is in experiments/.)
# out: D/blocks_cmp.gpkg, D/luca_cmp.json
import json, os, numpy as np, pandas as pd, geopandas as gpd, shapely
from rlconfig import load, d
C = load(); M = C.metric_crs
def luca(f):
    L = pd.read_csv(f, sep='|', dtype=str); tot = L[L.BLOCK_GEOID == 'TOTAL'].iloc[0]; ung = L[L.BLOCK_GEOID == 'UNGEOCODED']
    L = L[L.TRACT.notna() & (L.TRACT != '')].copy(); L['geoid'] = L.BLOCK_GEOID.str[:15]; L['luca'] = L.TOTAL_HOUSING_UNITS.astype(int)
    return L.groupby('geoid').luca.sum(), int(tot.TOTAL_HOUSING_UNITS), int(ung.TOTAL_HOUSING_UNITS.astype(int).sum())
def count(blocks, pts, name):
    j = gpd.sjoin(gpd.GeoDataFrame(geometry=pts.geometry.values, crs=pts.crs).to_crs(blocks.crs), blocks[['GEOID20', 'geometry']], predicate='within')
    blocks[name] = j.groupby('GEOID20').size().reindex(blocks.GEOID20).fillna(0).astype(int).values
def cent(g): return gpd.GeoDataFrame(geometry=g.to_crs(M).centroid, crs=M)
def fema(path):
    F = gpd.read_file(path); return F[F.OCC_CLS == 'Residential']
def summary(B, cols, by='TRACTCE20'):
    t = B.groupby(by)[cols].sum(); t.loc['Total'] = t.sum(); return t
K = gpd.read_file(d(C, 'blocks.gpkg')); lu, tot, ung = luca(d(C, 'luca', os.path.basename(C.census.luca_url)))
K['luca'] = K.GEOID20.map(lu).fillna(0).astype(int); K['hu2020'] = K.HOUSING20
a = pd.read_parquet(d(C, 'addresses.parquet')); A = gpd.GeoDataFrame(a, geometry=shapely.from_wkb(a.geometry), crs=4326)
count(K, A, 'nad')
kb = pd.read_parquet(d(C, 'buildings.parquet')); KB = gpd.GeoDataFrame(kb, geometry=shapely.from_wkb(kb.geometry), crs=4326)
KB = KB[KB.to_crs(M).area >= 40]; count(K, cent(KB), 'fp40')
count(K, cent(fema(d(C, 'fema.geojson'))), 'fema_res')
kc = ['hu2020', 'luca', 'nad', 'fp40', 'fema_res']
tk = summary(K, kc); print(C.title, '\n', tk.to_string())
def kcorr(a, b): return round(float(np.corrcoef(K[a], K[b])[0, 1]), 3)
out = dict(county_total=tot, ungeocoded=ung, tracts=tk.reset_index().to_dict('records'),
           corr={f'{x}~luca': kcorr(x, 'luca') for x in ['hu2020', 'nad', 'fp40', 'fema_res']},
           nad_gt_luca=dict(blocks=int((K.nad > K.luca).sum()), extra=int((K.nad - K.luca).clip(0).sum())),
           fp_gt_luca=dict(blocks=int((K.fp40 > K.luca + 2).sum()), extra=int((K.fp40 - K.luca).clip(0).sum())),
           luca0_nad=int(K.nad[K.luca == 0].sum()), luca0_fp=int(K.fp40[K.luca == 0].sum()))
print(json.dumps({k: v for k, v in out.items() if k != 'tracts'}, indent=1))
K.to_crs(4326).to_file(d(C, 'blocks_cmp.gpkg'))
json.dump({C.name: out}, open(d(C, 'luca_cmp.json'), 'w'), indent=1, default=int)
