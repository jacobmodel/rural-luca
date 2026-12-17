# Step 9. Merge lidar roofs; score roofs, addresses and footprints against each other; flag roofs on roads;
# list lidar-only candidates (queue l).
#  - a roof is "lidar-only" (lonly) unless a footprint is within 3 m
#  - queue l: lidar-only roofs 40 m2+ with no address point within 30 m
#  - on_road: roof touches a 4 m buffer around a road centreline (mostly bridges). Flagged, not removed.
# out: D/lidar_roofs.gpkg, W/lidar_scored.gpkg, W/addr_scored2.gpkg, W/bldg_scored2.gpkg, W/cand_l.csv
import json, glob, numpy as np, pandas as pd, geopandas as gpd, shapely
from shapely.geometry import shape
from rlconfig import load, d, w
C = load(); M = C.metric_crs; P = C.proj_crs
R = []
for f in glob.glob(d(C, 'lidar_w*.jsonl')) + glob.glob(d(C, 'lidar_f*.jsonl')):
    for l in open(f):
        dd = json.loads(l)
        for b in dd['b']: R.append((shape(b['g']), b['a'], b['h']))
LI = gpd.GeoDataFrame(dict(area=[r[1] for r in R], h=[r[2] for r in R]), geometry=[r[0] for r in R], crs=P)
LI.to_file(d(C, 'lidar_roofs.gpkg')); LI = LI.to_crs(M)
kb = pd.read_parquet(d(C, 'buildings.parquet')); KB = gpd.GeoDataFrame(geometry=shapely.from_wkb(kb.geometry), crs=4326).to_crs(M)
FE = gpd.read_file(d(C, 'fema.geojson')).to_crs(M)
AD = gpd.read_file(d(C, 'addr_scored.gpkg')).to_crs(M)
# lidar roof matched to a footprint if within 3 m of one
j = gpd.sjoin_nearest(LI, KB[['geometry']], how='left', distance_col='d_fp', max_distance=50)
LI['d_fp'] = j.groupby(level=0).d_fp.min()
j = gpd.sjoin_nearest(LI, AD[['geometry']], how='left', distance_col='d_ad', max_distance=200)
LI['d_ad'] = j.groupby(level=0).d_ad.min()
j = gpd.sjoin_nearest(LI, FE[['geometry']], how='left', distance_col='d_fe', max_distance=200)
LI['d_fe'] = j.groupby(level=0).d_fe.min()
LI['lonly'] = ~(LI.d_fp <= 3)
# roofs on a mapped road (4 m either side of the centreline)
sg = pd.read_parquet(d(C, 'segments.parquet'))
S = gpd.GeoDataFrame(sg.drop(columns=['geometry']), geometry=shapely.from_wkb(sg.geometry), crs=4326).to_crs(M)
road = S[S['class'].isin(['motorway', 'trunk', 'primary', 'secondary', 'tertiary', 'residential', 'unclassified', 'service', 'living_street', 'track', 'unknown'])] if 'class' in S else S
LI['on_road'] = LI.intersects(road.buffer(4).union_all())
LI.to_file(w(C, 'lidar_scored.gpkg'))
lo = LI[LI.lonly]
j = gpd.sjoin_nearest(AD, lo[['geometry']], how='left', distance_col='d_li', max_distance=200)
AD['d_li'] = j.groupby(level=0).d_li.min()
j = gpd.sjoin_nearest(AD, LI[['geometry']], how='left', distance_col='d_lia', max_distance=200)
AD['d_lia'] = j.groupby(level=0).d_lia.min()
AD.to_file(w(C, 'addr_scored2.gpkg'))
B = gpd.read_file(d(C, 'bldg40_scored.gpkg')).to_crs(M)
j = gpd.sjoin_nearest(B, LI[['geometry']], how='left', distance_col='d_li', max_distance=200)
B['d_li'] = j.groupby(level=0).d_li.min()
j = gpd.sjoin_nearest(B, FE[['geometry']], how='left', distance_col='d_fe', max_distance=200)
B['d_fe'] = j.groupby(level=0).d_fe.min()
B.to_file(w(C, 'bldg_scored2.gpkg'))
print('lidar roofs', len(LI), 'matched to footprint', int((~LI.lonly).sum()), 'lidar-only', len(lo), 'on road', int(LI.on_road.sum()))
print('lidar-only by addr<=30:', int((lo.d_ad <= 30).sum()), ' >30:', int((lo.d_ad > 30).sum()), ' >30 & area>=40:', int(((lo.d_ad > 30) & (lo.area >= 40)).sum()), '& fema<=15', int(((lo.d_ad > 30) & (lo.area >= 40) & (lo.d_fe <= 15)).sum()))
na = AD[AD.d_fp > 30]; print('addr no fp', len(na), 'fema<=30', int((na.d_fe <= 30).sum()), 'lidar-only<=30', int((na.d_li <= 30).sum()), 'any lidar<=30', int((na.d_lia <= 30).sum()))
print('bldg no addr', int((B.d_addr > 30).sum()), 'with lidar roof<=5', int(((B.d_addr > 30) & (B.d_li <= 5)).sum()))
print('footprints >=40 with lidar roof within 5 m', int((B.d_li <= 5).sum()), 'of', len(B))
c = lo[(~(lo.d_ad <= 30)) & (lo.area >= 40)].copy(); c['geometry'] = c.representative_point(); c = c.to_crs(P)
pd.DataFrame(dict(key=['l' + str(i) for i in c.index], x=c.geometry.x, y=c.geometry.y)).to_csv(w(C, 'cand_l.csv'), index=False)
