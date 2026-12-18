"""Model results:
 - model buildings (score >= 0.5, >= 20 m2) from both runs, deduplicated across overlapping windows
   (a detection overlapping a higher-scoring one by >= 50% of the smaller area is dropped)
 - queue a / m: per address with no footprint, distance to the nearest model building (within 30 m) that does not
   touch a 40 m2+ footprint; model-only flag mo = model and no lidar roof and no FEMA structure within 30 m
 - queue e: per FEMA residential structure with no address within 30 m: footprint / lidar roof within 3 m, model
   building touching a 3 m buffer
out: W/det/model_bldg.gpkg, W/det/a_model.csv, W/det/e_scored.csv
"""
import warnings

from ..geo import dedupe, nearest
from ..rules import R, LIDAR_FP, model_only, queue_a, fema_confirmed
from .detect import outputs

MIN_SCORE, MIN_M2 = 0.5, 20


def buildings(C, files, runs):
    """Model detections from the given files, score and size cut applied, buffered by 0 (valid), sorted by score."""
    import geopandas as gpd, pandas as pd
    D = pd.concat([gpd.read_file(f).assign(run=r) for f, r in zip(files, runs)], ignore_index=True)
    D = gpd.GeoDataFrame(D, geometry='geometry', crs=C.proj_crs)
    D = D[(D.score >= MIN_SCORE) & (D.area_m2 >= MIN_M2)].copy(); D['geometry'] = D.buffer(0)
    return D.sort_values('score', ascending=False).reset_index(drop=True)


def on(G, B):
    import geopandas as gpd
    return G.index.isin(gpd.sjoin(G, B[['geometry']], predicate='intersects').index)


def run(C):
    import geopandas as gpd, pandas as pd
    warnings.filterwarnings('ignore')
    P, FT = C.proj_crs, C.FT
    B = gpd.read_file(C.w('bldg_scored2.gpkg')).to_crs(P)
    LR = gpd.read_file(C.d('lidar_roofs.gpkg')).to_crs(P)
    D = buildings(C, outputs(C), ['a', 'e'])
    M = D.loc[dedupe(D, 0.5)].copy().reset_index(drop=True)
    M['on_fp'] = on(M, B)
    M[['score', 'area_m2', 'on_fp', 'geometry']].to_file(C.w('det', 'model_bldg.gpkg'))
    print('model buildings', len(M), 'not on a footprint', int((~M.on_fp).sum()))
    # queue a: addresses with no footprint; each run is scored on its own detections
    A = gpd.read_file(C.w('addr_scored2.gpkg')).to_crs(P)
    T = A[queue_a(A.d_fp)].copy()
    Da = D[D.run == 'a'].copy(); Mo = Da[~on(Da, B)]
    j = gpd.sjoin_nearest(T[['geometry']], Mo[['geometry', 'score']], max_distance=R * FT, distance_col='dm')
    j = j.sort_values('dm'); j = j[~j.index.duplicated()]
    T['dmo'] = (j.dm / FT).reindex(T.index); T['mscore'] = j.score.reindex(T.index)
    T['model'] = T.dmo.notna(); T['mo'] = model_only(T.model, T.d_lia, T.d_fe)
    T[['dmo', 'mscore', 'model', 'mo']].to_csv(C.w('det', 'a_model.csv'))
    print('a: model', int(T.model.sum()), 'model-only', int(T.mo.sum()))
    # queue e: FEMA residential with no address within 30 m
    E = gpd.read_file(C.w('det', 'fema_noaddr.gpkg')).merge(pd.read_csv(C.w('det', 'fema_keymap.csv')), on='key')
    E['d_fp'] = nearest(E, B, 100 * FT, FT); E['d_li'] = nearest(E, LR, 100 * FT, FT); E['d_ad'] = nearest(E, A, 200 * FT, FT)
    De = D[D.run == 'e']
    jm = gpd.sjoin(E[['geometry']].assign(geometry=E.buffer(LIDAR_FP * FT)), De[['geometry', 'score']], predicate='intersects')
    E['mscore'] = jm.groupby(level=0).score.max().reindex(E.index)
    E['fp'] = E.d_fp <= LIDAR_FP; E['lidar'] = E.d_li <= LIDAR_FP; E['model'] = E.mscore.notna()
    E.drop(columns='geometry').to_csv(C.w('det', 'e_scored.csv'), index=False)
    conf = fema_confirmed(E.fp, E.lidar, E.model)
    print('e:', len(E), 'confirmed', int(conf.sum()), '| none of three', int((~conf).sum()), '| model only', int((E.model & ~E.fp & ~E.lidar).sum()))
