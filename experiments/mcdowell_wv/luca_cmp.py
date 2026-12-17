# Compare 2030 LUCA block address counts (Census MAF, Aug 2026) with 2020 Census housing, field truth (McDowell SHAPE),
# address points (Martin NAD), footprints, FEMA residential structures and (Martin) 2024 lidar roofs.
import json, glob, os, numpy as np, pandas as pd, geopandas as gpd, shapely
def luca(f):
    L = pd.read_csv(f, sep='|', dtype=str); tot = L[L.BLOCK_GEOID == 'TOTAL'].iloc[0]; ung = L[L.BLOCK_GEOID == 'UNGEOCODED']
    L = L[L.TRACT.notna() & (L.TRACT != '')].copy(); L['geoid'] = L.BLOCK_GEOID.str[:15]; L['luca'] = L.TOTAL_HOUSING_UNITS.astype(int)
    return L.groupby('geoid').luca.sum(), int(tot.TOTAL_HOUSING_UNITS), int(ung.TOTAL_HOUSING_UNITS.astype(int).sum())
def count(blocks, pts, name):
    j = gpd.sjoin(gpd.GeoDataFrame(geometry=pts.geometry.values, crs=pts.crs).to_crs(blocks.crs), blocks[['GEOID20', 'geometry']], predicate='within')
    blocks[name] = j.groupby('GEOID20').size().reindex(blocks.GEOID20).fillna(0).astype(int).values
def cent(g): return gpd.GeoDataFrame(geometry=g.to_crs(32617).centroid, crs=32617)
def fema(path):
    F = gpd.read_file(path); return F[F.OCC_CLS == 'Residential']
def summary(B, cols, by='TRACTCE20'):
    t = B.groupby(by)[cols].sum(); t.loc['Total'] = t.sum(); return t
out = {}
# ---------------- McDowell, WV
B = gpd.read_file('data/luca54/blocks.gpkg'); lu, tot, ung = luca('data/luca54/Census_Address_Block_Counts_25404700000.txt')
B['luca'] = B.GEOID20.map(lu).fillna(0).astype(int); B['hu2020'] = B.HOUSING20
p = gpd.read_file('data/eval_points.gpkg'); p = p[p.status != 'background']
sv = p[p.status != 'unsurveyed_list']; new = sv.is_new.astype(bool); vac = sv.status == 'vacant_unlivable'
count(B, sv[~new], 'listed'); count(B, sv[new & ~vac], 'new_live'); count(B, sv[new & vac], 'new_vac'); count(B, sv[~vac], 'live')
count(B, sv, 'shape_all'); count(B, p[p.status == 'unsurveyed_list'], 'list_unsurveyed')
b = gpd.read_file('data/overture/buildings.gpkg'); b = b[b.to_crs(32617).area >= 40]; count(B, cent(b), 'fp40')
count(B, cent(fema('data/fema/structures.geojson')), 'fema_res')
surveyed = ['953600', '953800', '953900', '954000', '954200']; S = B[B.TRACTCE20.isin(surveyed)].copy()
cols = ['hu2020', 'luca', 'listed', 'shape_all', 'live', 'new_live', 'fp40', 'fema_res']
t = summary(S, cols); print('McDowell surveyed tracts\n', t.to_string())
# blocks where SHAPE found new units: did the Census list already have room for them?
w = S[S.new_live > 0]
blk = dict(blocks=len(w), new_live=int(w.new_live.sum()), listed=int(w.listed.sum()), shape_all=int(w.shape_all.sum()), luca=int(w.luca.sum()), hu2020=int(w.hu2020.sum()),
           luca_ge_shape=int((w.luca >= w.shape_all).sum()), luca_ge_listed_plus_new=int((w.luca >= w.listed + w.new_live).sum()), luca_gt_listed=int((w.luca > w.listed).sum()))
wo = S[(S.new_live == 0) & (S.shape_all > 0)]
blk0 = dict(blocks=len(wo), listed=int(wo.listed.sum()), shape_all=int(wo.shape_all.sum()), luca=int(wo.luca.sum()), hu2020=int(wo.hu2020.sum()))
# block-level agreement
def corr(a, b): return round(float(np.corrcoef(S[a], S[b])[0, 1]), 3)
cr = {f'{a}~shape_all': corr(a, 'shape_all') for a in ['luca', 'hu2020', 'listed', 'fp40', 'fema_res']}
# blocks Census thinks are empty that SHAPE found homes in, and vice versa
gap = dict(luca0_shape_live=int(((S.luca == 0) & (S.live > 0)).sum()), units_there=int(S.live[(S.luca == 0)].sum()),
           new_in_luca0=int(S.new_live[S.luca == 0].sum()),
           luca_pos_shape0=int(((S.luca > 0) & (S.shape_all == 0)).sum()), luca_units_there=int(S.luca[(S.shape_all == 0)].sum()))
# does LUCA - listed predict where new units are? (blocks with any listed or LUCA units)
S['excess'] = S.luca - S.listed; e = S[(S.luca + S.shape_all) > 0]
from sklearn.metrics import roc_auc_score
ex = dict(auc_excess_new=round(float(roc_auc_score(e.new_live > 0, e.excess)), 3),
          top=[dict(k=k, blocks=int((e.excess >= k).sum()), with_new=int(((e.excess >= k) & (e.new_live > 0)).sum()), new_units=int(e.new_live[e.excess >= k].sum())) for k in (1, 3, 5, 10)],
          all_blocks=len(e), blocks_with_new=int((e.new_live > 0).sum()))
fpx = S.fp40 - S.listed; ex['auc_fp_excess_new'] = round(float(roc_auc_score(e.new_live > 0, (e.fp40 - e.listed))), 3)
out['mcdowell'] = dict(county_total=tot, ungeocoded=ung, hu2020_county=int(B.hu2020.sum()), county_list_total=int(len(p[~p.is_new.astype(bool)])),
                       tracts=t.reset_index().to_dict('records'), new_blocks=blk, other_blocks=blk0, corr=cr, gap=gap, excess=ex)
print(json.dumps({k: v for k, v in out['mcdowell'].items() if k != 'tracts'}, indent=1))
S.to_crs(4326).to_file('data/luca54/blocks_cmp.gpkg')
# ---------------- Martin, KY
K = gpd.read_file('data/ky/blocks.gpkg'); lu, tot, ung = luca('data/ky/luca/Census_Address_Block_Counts_22115900000.txt')
K['luca'] = K.GEOID20.map(lu).fillna(0).astype(int); K['hu2020'] = K.HOUSING20
a = pd.read_parquet('data/ky/addresses.parquet'); A = gpd.GeoDataFrame(a, geometry=shapely.from_wkb(a.geometry), crs=4326)
count(K, A, 'nad')
kb = pd.read_parquet('data/ky/buildings.parquet'); KB = gpd.GeoDataFrame(kb, geometry=shapely.from_wkb(kb.geometry), crs=4326)
KB = KB[KB.to_crs(32617).area >= 40]; count(K, cent(KB), 'fp40')
count(K, cent(fema('data/ky/fema.geojson')), 'fema_res')
kc = ['hu2020', 'luca', 'nad', 'fp40', 'fema_res']
lid = sorted(glob.glob('data/ky/lidar_w*.jsonl'))
tk = summary(K, kc); print('Martin\n', tk.to_string())
def kcorr(a, b): return round(float(np.corrcoef(K[a], K[b])[0, 1]), 3)
out['martin'] = dict(county_total=tot, ungeocoded=ung, tracts=tk.reset_index().to_dict('records'),
                     corr={f'{x}~luca': kcorr(x, 'luca') for x in ['hu2020', 'nad', 'fp40', 'fema_res']},
                     nad_gt_luca=dict(blocks=int((K.nad > K.luca).sum()), extra=int((K.nad - K.luca).clip(0).sum())),
                     fp_gt_luca=dict(blocks=int((K.fp40 > K.luca + 2).sum()), extra=int((K.fp40 - K.luca).clip(0).sum())),
                     luca0_nad=int(K.nad[K.luca == 0].sum()), luca0_fp=int(K.fp40[K.luca == 0].sum()))
print(json.dumps({k: v for k, v in out['martin'].items() if k != 'tracts'}, indent=1))
K.to_crs(4326).to_file('data/ky/blocks_cmp.gpkg')
json.dump(out, open('data/luca_cmp.json', 'w'), indent=1, default=int)
