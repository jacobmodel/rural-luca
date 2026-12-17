# Step 4. County polygon (from Overture divisions), the search zone (100 m around drivable roads and address
# points, clipped to the county) and the lidar work tiles (work_tile x work_tile squares in proj_crs units that
# touch the zone).
# out: D/county.gpkg, D/zone.gpkg, D/lidar_tiles.json
import json, numpy as np, pandas as pd, geopandas as gpd, shapely
from shapely.geometry import box
from rlconfig import load, d
C = load(); P = C.proj_crs
c = pd.read_parquet(d(C, 'counties.parquet'))
K = gpd.GeoDataFrame(c, geometry=shapely.from_wkb(c.geometry), crs=4326)
m = K[[n['primary'] == C.county_name for n in K.names]]
assert len(m), f'{C.county_name} not found in counties.parquet: {[n["primary"] for n in K.names]}'
m[['id', 'geometry']].to_file(d(C, 'county.gpkg')); print('county', m.to_crs(P).area.sum() / C.FT ** 2 / 2589988.11, 'sq mi')
m = m.to_crs(P).union_all()
s = pd.read_parquet(d(C, 'segments.parquet')); S = gpd.GeoDataFrame(s, geometry=shapely.from_wkb(s.geometry), crs=4326).to_crs(P)
r = S[(S['subtype'] == 'road') & ~S['class'].isin(C.zone.exclude_road_classes)]
a = pd.read_parquet(d(C, 'addresses.parquet')); A = gpd.GeoDataFrame(a, geometry=shapely.from_wkb(a.geometry), crs=4326).to_crs(P); A = A[A.within(m)]
F = C.FT
z = r.buffer(C.zone.road_buffer_m * F).union_all().union(A.buffer(C.zone.addr_buffer_m * F).union_all()).intersection(m)
gpd.GeoSeries([z], crs=P).to_file(d(C, 'zone.gpkg'))
x0, y0, x1, y1 = z.bounds; T = C.lidar.work_tile
tiles = [[x, y, x + T, y + T] for x in np.arange(x0 // T * T, x1, T) for y in np.arange(y0 // T * T, y1, T) if box(x, y, x + T, y + T).intersects(z)]
json.dump([[float(v) for v in t] for t in tiles], open(d(C, 'lidar_tiles.json'), 'w')); print(len(tiles), 'tiles', round(z.area / F / F / 1e6, 1), 'km2')
