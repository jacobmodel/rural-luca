"""Lidar work tiles: 500 m UTM 11N cells in the pilot area within 50 m of a 2020 building outline, FEMA structure or
address point. Writes $R/data/lidar_tiles.json ([x0, y0, x1, y1] per tile) for lidar_ept.py.
The pilot's own tile list (1,249 tiles) was made by a step not kept; this rule covers nearly all of it.
usage: R=out/palmdale_ca python tiles.py"""
import json, os
import numpy as np, pandas as pd, geopandas as gpd
from shapely.geometry import box
R = os.environ.get('R', 'out/palmdale_ca'); U = 32611; T = 500
area = gpd.read_file(R + '/data/pd_area.geojson').to_crs(U).geometry.iloc[0]
x0, y0, x1, y1 = area.bounds
G = gpd.GeoDataFrame(geometry=[box(x, y, x + T, y + T) for x in np.arange(x0 // T * T, x1, T) for y in np.arange(y0 // T * T, y1, T)], crs=U)
G = G[G.intersects(area)]
S = pd.concat([gpd.read_parquet(f'{R}/data/{n}.parquet').to_crs(U).geometry for n in ['outlines', 'fema', 'cams']])
S = gpd.GeoDataFrame(geometry=S.buffer(50).values, crs=U)
G = G[G.index.isin(gpd.sjoin(G, S, predicate='intersects').index)]
tiles = sorted([list(map(float, g.bounds)) for g in G.geometry], key=lambda b: (b[1], b[0]))
json.dump(tiles, open(R + '/data/lidar_tiles.json', 'w'))
print(len(tiles), 'tiles')
