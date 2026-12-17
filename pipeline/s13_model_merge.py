# Step 13. Model results:
#  - model buildings (score >= 0.5, >= 20 m2) from both runs, deduplicated across overlapping windows
#    (a detection overlapping a higher-scoring one by >= 50% of the smaller area is dropped)
#  - queue a / m: per address with no footprint, distance to the nearest model building (within 30 m) that does
#    not touch a 40 m2+ footprint; model-only flag mo = model and no lidar roof and no FEMA structure within 30 m
#  - queue e: per FEMA residential structure with no address within 30 m: footprint / lidar roof within 3 m,
#    model building touching a 3 m buffer
# out: W/det/model_bldg.gpkg, W/det/a_model.csv, W/det/e_scored.csv
import pandas as pd, geopandas as gpd, numpy as np, warnings
warnings.filterwarnings('ignore')
from rlconfig import load, d, w
C = load(); P = C.proj_crs; FT = C.FT; S, R = C.model.source, float(C.model.res_m)
B = gpd.read_file(w(C, 'bldg_scored2.gpkg')).to_crs(P)
LR = gpd.read_file(d(C, 'lidar_roofs.gpkg')).to_crs(P)
D = pd.concat([gpd.read_file(w(C, 'det', f'targets_{S}_{R}.gpkg')).assign(run='a'),
               gpd.read_file(w(C, 'det', f'fema_{S}_{R}.gpkg')).assign(run='e')], ignore_index=True)
D = gpd.GeoDataFrame(D, geometry='geometry', crs=P)
D = D[(D.score >= 0.5) & (D.area_m2 >= 20)].copy()
D['geometry'] = D.buffer(0)
# dedupe: same building seen from neighbouring windows -> keep the highest score
D = D.sort_values('score', ascending=False).reset_index(drop=True)
keep = []; taken = np.zeros(len(D), bool); sidx = D.sindex
for i, g in enumerate(D.geometry):
    if taken[i]: continue
    keep.append(i)
    for j in sidx.query(g, predicate='intersects'):
        if j != i and not taken[j]:
            h = D.geometry[j]; inter = g.intersection(h).area
            if inter >= 0.5 * min(g.area, h.area): taken[j] = True
M = D.loc[keep].copy().reset_index(drop=True)
M['on_fp'] = M.index.isin(gpd.sjoin(M, B[['geometry']], predicate='intersects').index)
M[['score', 'area_m2', 'on_fp', 'geometry']].to_file(w(C, 'det', 'model_bldg.gpkg'))
print('model buildings', len(M), 'not on a footprint', int((~M.on_fp).sum()))
# queue a: addresses with no footprint
A = gpd.read_file(w(C, 'addr_scored2.gpkg')).to_crs(P)
T = A[~(A.d_fp <= 30)].copy()
Da = D[D.run == 'a'].copy(); Da['on_fp'] = Da.index.isin(gpd.sjoin(Da, B[['geometry']], predicate='intersects').index)
Mo = Da[~Da.on_fp]   # each set is scored against its own run
j = gpd.sjoin_nearest(T[['geometry']], Mo[['geometry', 'score']], max_distance=30 * FT, distance_col='dm')
j = j.sort_values('dm'); j = j[~j.index.duplicated()]
T['dmo'] = (j.dm / FT).reindex(T.index); T['mscore'] = j.score.reindex(T.index)
T['model'] = T.dmo.notna(); T['lidar'] = T.d_lia <= 30; T['fema'] = T.d_fe <= 30
T['mo'] = T.model & ~T.lidar & ~T.fema
T[['dmo', 'mscore', 'model', 'mo']].to_csv(w(C, 'det', 'a_model.csv'))
print('a: model', int(T.model.sum()), 'model-only', int(T.mo.sum()))
# queue e: FEMA residential with no address within 30 m
E = gpd.read_file(w(C, 'det', 'fema_noaddr.gpkg')); km = pd.read_csv(w(C, 'det', 'fema_keymap.csv'))
E = E.merge(km, on='key')
def near(G, O, r):
    jj = gpd.sjoin_nearest(G[['geometry']], O[['geometry']], max_distance=r * FT, distance_col='d')
    jj = jj[~jj.index.duplicated()]; return (jj.d / FT).reindex(G.index)
E['d_fp'] = near(E, B, 100); E['d_li'] = near(E, LR, 100); E['d_ad'] = near(E, A, 200)
De = D[D.run == 'e']
jm = gpd.sjoin(E[['geometry']].assign(geometry=E.buffer(3 * FT)), De[['geometry', 'score']], predicate='intersects')
E['mscore'] = jm.groupby(level=0).score.max().reindex(E.index)
E['fp'] = E.d_fp <= 3; E['lidar'] = E.d_li <= 3; E['model'] = E.mscore.notna()
E.drop(columns='geometry').to_csv(w(C, 'det', 'e_scored.csv'), index=False)
print('e:', len(E)); print(pd.crosstab(E.model, [E.fp, E.lidar], margins=True))
print('none of three', int((~E.fp & ~E.lidar & ~E.model).sum()), '| model only', int((E.model & ~E.fp & ~E.lidar).sum()),
      '| not in footprints but lidar or model', int((~E.fp & (E.lidar | E.model)).sum()))
print('by FEMA validation method:'); print(pd.crosstab(E.VAL_METHOD, E.fp | E.lidar | E.model, margins=True))
print('size (m2) where nothing sees it vs something:', E.groupby(E.fp | E.lidar | E.model).SQMETERS.median().to_dict())
