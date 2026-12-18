"""Lidar work tiles for every county, and, for counties with CFG['lidar']['kind'] == 'raster' (Marin), roofs from the
2019 Marin County lidar surfaces (MarinMap image services), one 500 m UTM 10N tile at a time.
A 0.5 m cell is roof when the surface model is 2.5 to 25 m above the ground model and the county's canopy height
model (which sets lidar-classified buildings to 0) is under 0.5 m. Connected roof cells of 30 to 3,000 m2 make a roof.
Tiles: 500 m cells in the pilot area within 50 m of a building footprint, FEMA structure or address point.
usage: COUNTY=marin python lidar_roofs.py [workers=6]   -> $R/data/lidar_tiles.json, lidar_roofs.jsonl (restartable)
       COUNTY=napa python lidar_roofs.py tiles     -> $R/data/lidar_tiles.json only (then lidar_ept.py)"""
import io, json, os, sys, concurrent.futures as cf
import numpy as np, pandas as pd, geopandas as gpd, rasterio, rasterio.features
from rasterio.transform import from_origin
from scipy import ndimage as ndi
from shapely.geometry import shape, box, mapping
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import p, U, get, CFG, FT

LIDAR = CFG['lidar']

T, CELL, PAD = 500, 0.5, 20


def surf(kind, b, px):
    raw = get(LIDAR[kind] + '/exportImage', dict(bbox=','.join(map(str, b)), bboxSR=U, imageSR=U, size=f'{px},{px}', format='tiff',
                                              pixelType='F32', noData='', interpolation='RSP_NearestNeighbor', f='image'), binary=True)
    with rasterio.open(io.BytesIO(raw)) as d: return d.read(1).astype('float32')


def height(b, px):
    """Height above ground (m) and the canopy model (m) over box b, px x px."""
    dsm, dem, chm = (surf(k, b, px) for k in ('dsm', 'dem', 'chm'))
    h = (dsm - dem) * FT; h[(dsm < -1000) | (dem < -1000)] = 0
    return h, np.where(chm < -1000, 0, chm) * FT


def roofs(b):
    px = int(round((b[2] - b[0]) / CELL)); h, chm = height(b, px)
    roof = (h >= 2.5) & (h < 25) & (chm < 0.5)
    roof = ndi.binary_closing(ndi.binary_opening(roof, iterations=1), iterations=1)
    lab, n = ndi.label(roof); out = []
    if n:
        areas = ndi.sum(roof, lab, range(1, n + 1)) * CELL ** 2
        keep = np.zeros(n + 1, bool); keep[1:] = (areas >= 30) & (areas <= 3000)
        med = ndi.median(h, lab, range(1, n + 1))
        for geom, v in rasterio.features.shapes(lab.astype('int32'), mask=keep[lab], transform=from_origin(b[0], b[3], CELL, CELL)):
            v = int(v); out.append(dict(g=shape(geom).simplify(CELL * 0.7), a=float(areas[v - 1]), h=round(float(med[v - 1]), 1)))
    return out


def tiles():
    area = gpd.read_file(p('data', 'area.geojson')).to_crs(U).geometry.iloc[0]
    x0, y0, x1, y1 = area.bounds
    G = gpd.GeoDataFrame(geometry=[box(x, y, x + T, y + T) for x in np.arange(x0 // T * T, x1, T) for y in np.arange(y0 // T * T, y1, T)], crs=U)
    G = G[G.intersects(area)]
    Sx = pd.concat([gpd.read_parquet(p('data', n + '.parquet')).to_crs(U).geometry for n in ['outlines', 'fema', 'addr']])
    Sx = gpd.GeoDataFrame(geometry=Sx.buffer(50).values, crs=U)
    G = G[G.index.isin(gpd.sjoin(G, Sx, predicate='intersects').index)]
    return sorted([list(map(float, g.bounds)) for g in G.geometry], key=lambda b: (b[1], b[0]))


def main(workers=6):
    tl = tiles(); json.dump(tl, open(p('data', 'lidar_tiles.json'), 'w')); fn = p('data', 'lidar_roofs.jsonl')
    done = {json.loads(l)['t'] for l in open(fn)} if os.path.exists(fn) else set()
    todo = [i for i in range(len(tl)) if i not in done]; print(len(tl), 'tiles,', len(todo), 'to do', flush=True)

    def one(i):
        x0, y0, x1, y1 = tl[i]; B = roofs((x0 - PAD, y0 - PAD, x1 + PAD, y1 + PAD)); core = box(x0, y0, x1, y1)
        return i, [dict(g=mapping(r['g']), a=round(r['a'], 1), h=r['h']) for r in B if core.contains(r['g'].centroid)]
    with open(fn, 'a') as f, cf.ThreadPoolExecutor(workers) as ex:
        for k, (i, b) in enumerate(ex.map(one, todo)):
            f.write(json.dumps(dict(t=i, b=b)) + '\n'); f.flush()
            if k % 50 == 0: print(k, 'tiles', flush=True)
    print('done')


if __name__ == '__main__':
    if sys.argv[1:2] == ['tiles']:
        tl = tiles(); json.dump(tl, open(p('data', 'lidar_tiles.json'), 'w')); print(len(tl), 'tiles')
    else: main(*map(int, sys.argv[1:2]))
