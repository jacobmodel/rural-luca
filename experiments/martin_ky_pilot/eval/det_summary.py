# Summarise the model run over the addresses with no footprint within 30 m: model building within 30 m
# (score >= thr, >= 20 m2, not on an existing 40 m2+ footprint) vs lidar roof and FEMA, at three thresholds.
import os, sys, pandas as pd, geopandas as gpd, warnings
warnings.filterwarnings('ignore')
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from rlconfig import load, w
C = load(); S, R = C.model.source, float(C.model.res_m)
T = pd.read_csv(w(C, 'det', 'targets.csv')); D = gpd.read_file(sys.argv[1] if len(sys.argv) > 1 else w(C, 'det', f'targets_{S}_{R}.gpkg'))
A = gpd.read_file(w(C, 'addr_scored2.gpkg')); A['key'] = 't' + A.id.astype(str); A = A.set_index('key')
B = gpd.read_file(w(C, 'bldg_scored2.gpkg')).to_crs(C.proj_crs)
D['on_fp'] = D.index.isin(gpd.sjoin(D, B[['geometry']], predicate='intersects').index)
T = T.join(A[['d_lia', 'd_fe', 'fe_kind', 'in_zone']], on='key')
T['lidar'] = T.d_lia <= 30; T['fema'] = T.d_fe <= 30
print('targets', len(T), ' detections', len(D), ' on existing footprint', int(D.on_fp.sum()))
for thr in [0.3, 0.5, 0.7]:
    d = D[(D.score >= thr) & (D.area_m2 >= 20) & (D.d <= 30) & ~D.on_fp]
    T['model'] = T.key.isin(d.key)
    print(f'\n== threshold {thr}: model building within 30 m for {T.model.sum()} of {len(T)}')
    print(pd.crosstab(T.model, [T.lidar, T.fema], margins=True))
    print('model only (no lidar, no FEMA):', int((T.model & ~T.lidar & ~T.fema).sum()),
          '| any of model/lidar/FEMA:', int((T.model | T.lidar | T.fema).sum()),
          '| none of the three:', int((~T.model & ~T.lidar & ~T.fema).sum()))
    if thr == 0.5:
        T[['key', 'model', 'lidar', 'fema']].to_csv(w(C, 'det', 'targets_summary.csv'), index=False)
        print('area of nearest model building (m2):', d.sort_values('d').groupby('key').area_m2.first().describe().round(0).to_dict())
