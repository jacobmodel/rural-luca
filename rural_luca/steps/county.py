"""County polygon (Overture divisions), the search zone (road_buffer_m around drivable roads and addr_buffer_m around
address points, clipped to the county) and the lidar work tiles (work_tile squares in proj_crs units touching the zone).
out: D/county.gpkg, D/zone.gpkg, D/lidar_tiles.json
"""
import json

from ..geo import gdf_wkb, work_tiles


def run(C):
    import geopandas as gpd, pandas as pd, shapely
    P, F = C.proj_crs, C.FT
    K = gdf_wkb(pd.read_parquet(C.d('counties.parquet')))
    m = K[[n['primary'] == C.county_name for n in K.names]]
    assert len(m), f'{C.county_name} not found in counties.parquet: {[n["primary"] for n in K.names]}'
    m[['id', 'geometry']].to_file(C.d('county.gpkg')); print('county', m.to_crs(P).area.sum() / F ** 2 / 2589988.11, 'sq mi')
    m = m.to_crs(P).union_all()
    S = gdf_wkb(pd.read_parquet(C.d('segments.parquet'))).to_crs(P)
    r = S[(S['subtype'] == 'road') & ~S['class'].isin(C.zone.exclude_road_classes)]
    A = gdf_wkb(pd.read_parquet(C.d('addresses.parquet'))).to_crs(P); A = A[A.within(m)]
    z = r.buffer(C.zone.road_buffer_m * F).union_all().union(A.buffer(C.zone.addr_buffer_m * F).union_all()).intersection(m)
    gpd.GeoSeries([z], crs=P).to_file(C.d('zone.gpkg'))
    T = work_tiles(z.bounds, C.lidar.work_tile)
    shapely.prepare(z)
    tiles = [t for t, hit in zip(T, shapely.intersects(shapely.box(*zip(*T)), z)) if hit] if T else []
    json.dump([[float(v) for v in t] for t in tiles], open(C.d('lidar_tiles.json'), 'w'))
    print(len(tiles), 'tiles', round(z.area / F / F / 1e6, 1), 'km2')
