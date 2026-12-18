"""Roofs from a USGS 3DEP point cloud (EPT, public S3), one 500 m UTM 10N tile at a time, for counties with
CFG['lidar']['kind'] == 'ept'. Same roof rule as rural_luca/lidar_worker.py: a CELL m cell is roof when at least
NMIN non-ground points 2 to 25 m above ground lie in it, 75% or more of them single returns, they are 60% or more of
all points, their height spread is under 1.5 m and the top is 2.5 m or more above ground. Connected roof cells of
30 to 3,000 m2 make a roof.
Tiles: $R/data/lidar_tiles.json (lidar_roofs.py tiles). Writes $R/data/lidar_w{k}.jsonl (tiles k, k+N, ...);
restartable. Run with a Python that has PDAL (envs/pdal.yml); it needs no geopandas.
usage: COUNTY=napa python lidar_ept.py k N"""
import glob, json, os, sys
import numpy as np, pdal, rasterio.features
from rasterio.transform import from_origin
from scipy import ndimage as ndi
from shapely.geometry import shape, box, mapping
from pyproj import Transformer
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import p, U, CFG

CELL, PAD = float(os.environ.get('CELL', '1.0')), 25.0
NMIN = int(os.environ.get('NMIN', '3')); RES = float(os.environ.get('RES', '0'))
TM = Transformer.from_crs(U, 3857, always_xy=True)


def read(x0, y0, x1, y1):
    xs, ys = TM.transform([x0, x1, x0, x1], [y0, y0, y1, y1])
    rd = {"type": "readers.ept", "filename": CFG['lidar']['ept'], "bounds": f"([{min(xs)},{max(xs)}],[{min(ys)},{max(ys)}])", "threads": 4,
          **({"resolution": RES} if RES > 0 else {})}
    P = pdal.Pipeline(json.dumps([rd, {"type": "filters.range", "limits": "Classification![7:7],Classification![18:18]"},
                                  {"type": "filters.reprojection", "in_srs": "EPSG:3857", "out_srs": f"EPSG:{U}"},
                                  {"type": "filters.crop", "bounds": f"([{x0},{x1}],[{y0},{y1}])"}]))
    n = P.execute()
    return (np.concatenate(P.arrays) if n else None), n


def detect(x0, y0, x1, y1, min_area=30, max_area=3000):
    a, n = read(x0, y0, x1, y1)
    if a is None: return [], 0
    X, Y, Z = a['X'], a['Y'], a['Z']
    W = int(np.ceil((x1 - x0) / CELL)); H = int(np.ceil((y1 - y0) / CELL))
    c = np.clip(((X - x0) / CELL).astype(int), 0, W - 1); r = np.clip(((y1 - Y) / CELL).astype(int), 0, H - 1)
    gr = a['Classification'] == 2
    gz = np.full(W * H, np.inf); np.minimum.at(gz, (r * W + c)[gr], Z[gr]); gz = gz.reshape(H, W)
    miss = ~np.isfinite(gz)
    if miss.all(): return [], n
    ii = ndi.distance_transform_edt(miss, return_distances=False, return_indices=True)
    gz = ndi.median_filter(gz[ii[0], ii[1]], 3)
    hag = Z - gz[r, c]; ng = (a['Classification'] != 2) & (hag > 2.0) & (hag < 25)
    single = a['NumberOfReturns'] == 1; idx = r * W + c
    acc = lambda m: np.bincount(idx[m], minlength=W * H).reshape(H, W)
    n_all = acc(np.ones_like(ng)); n_ng = acc(ng); n_sg = acc(ng & single)
    hmax = np.full(W * H, -1.0); np.maximum.at(hmax, idx[ng], hag[ng]); hmax = hmax.reshape(H, W)
    hmin = np.full(W * H, 99.0); np.minimum.at(hmin, idx[ng], hag[ng]); hmin = hmin.reshape(H, W)
    roof = (n_ng >= NMIN) & (n_sg >= 0.75 * n_ng) & (n_ng >= 0.6 * n_all) & ((hmax - hmin) < 1.5) & (hmax >= 2.5)
    roof = ndi.binary_opening(roof, iterations=1) if CELL < 1.5 else roof
    roof = ndi.binary_closing(roof, iterations=1)
    lab, nl = ndi.label(roof); out = []
    if nl:
        areas = ndi.sum(roof, lab, range(1, nl + 1)) * CELL ** 2
        keep = np.zeros(nl + 1, bool); keep[1:] = (areas >= min_area) & (areas <= max_area)
        med = ndi.median(hmax, lab, range(1, nl + 1))
        for geom, v in rasterio.features.shapes(lab.astype('int32'), mask=keep[lab], transform=from_origin(x0, y1, CELL, CELL)):
            v = int(v); out.append(dict(geom=shape(geom).simplify(CELL * 0.7), area=float(areas[v - 1]), height=round(float(med[v - 1]), 1)))
    return out, n


def main(k, N):
    tiles = json.load(open(p('data', 'lidar_tiles.json'))); done = set()
    for f in glob.glob(p('data', 'lidar_w*.jsonl')):
        for line in open(f):
            try: done.add(json.loads(line)['t'])
            except Exception: pass
    with open(p('data', f'lidar_w{k}.jsonl'), 'a') as f:
        for i in range(k, len(tiles), N):
            if i in done: continue
            x0, y0, x1, y1 = tiles[i]
            for attempt in range(3):
                try: B, n = detect(x0 - PAD, y0 - PAD, x1 + PAD, y1 + PAD); break
                except Exception as e: print('retry', i, e, flush=True); B, n = None, 0
            if B is None: continue
            core = box(x0, y0, x1, y1)
            keep = [dict(g=mapping(b['geom']), a=round(b['area'], 1), h=b['height']) for b in B if core.contains(b['geom'].centroid)]
            f.write(json.dumps(dict(t=i, n=int(n), b=keep)) + '\n'); f.flush()
    print('worker', k, 'done', flush=True)


if __name__ == '__main__':
    main(int(sys.argv[1]), int(sys.argv[2]))
