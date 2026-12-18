"""Lidar roofs from the USGS CA_LosAngeles_B23 EPT (public S3), one 500 m UTM 11N tile at a time.
Same roof rule as rural_luca/lidar_worker.py (Martin pilot), coordinates in metres.
usage: R=out/palmdale_ca python lidar_ept.py k N   -> $R/data/lidar_w{k}.jsonl (tiles k, k+N, ...); restartable.
Run with a Python that has PDAL (envs/pdal.yml). Tiles from $R/data/lidar_tiles.json (tiles.py)."""
import glob, json, os, sys
import numpy as np, pdal, rasterio.features
from rasterio.transform import from_origin
from scipy import ndimage as ndi
from shapely.geometry import shape, box, mapping
from pyproj import Transformer

EPT = 'https://s3-us-west-2.amazonaws.com/usgs-lidar-public/CA_LosAngeles_1_B23/ept.json'
CELL, PAD = float(__import__("os").environ.get("CELL", "2.0")), 25.0
NMIN = int(__import__("os").environ.get("NMIN", "3"))
RES = float(__import__("os").environ.get("RES", "3"))
TM = Transformer.from_crs(32611, 3857, always_xy=True)

def detect(x0, y0, x1, y1, min_area=30, max_area=3000):
    xs, ys = TM.transform([x0, x1, x0, x1], [y0, y0, y1, y1])
    rd = {"type": "readers.ept", "filename": EPT, "bounds": f"([{min(xs)},{max(xs)}],[{min(ys)},{max(ys)}])", "threads": 4, **({"resolution": RES} if RES > 0 else {})}
    P = pdal.Pipeline(json.dumps([rd, {"type": "filters.range", "limits": "Classification![7:7],Classification![18:18]"},
                                  {"type": "filters.reprojection", "in_srs": "EPSG:3857", "out_srs": "EPSG:32611"},
                                  {"type": "filters.crop", "bounds": f"([{x0},{x1}],[{y0},{y1}])"}]))
    n = P.execute()
    if n == 0: return [], 0
    a = np.concatenate(P.arrays); X, Y, Z = a['X'], a['Y'], a['Z']
    W = int(np.ceil((x1 - x0) / CELL)); H = int(np.ceil((y1 - y0) / CELL))
    c = np.clip(((X - x0) / CELL).astype(int), 0, W - 1); r = np.clip(((y1 - Y) / CELL).astype(int), 0, H - 1)
    gr = a['Classification'] == 2
    gz = np.full(W * H, np.inf); np.minimum.at(gz, (r * W + c)[gr], Z[gr]); gz = gz.reshape(H, W)
    miss = ~np.isfinite(gz)
    if miss.all(): return [], n
    ii = ndi.distance_transform_edt(miss, return_distances=False, return_indices=True)
    gz = gz[ii[0], ii[1]]; gz = ndi.median_filter(gz, 3)
    hag = Z - gz[r, c]; ng = (a['Classification'] != 2) & (hag > 2.0) & (hag < 25)
    single = (a['NumberOfReturns'] == 1); idx = r * W + c
    def acc(m): return np.bincount(idx[m], minlength=W * H).reshape(H, W)
    n_all = acc(np.ones_like(ng)); n_ng = acc(ng); n_sg = acc(ng & single)
    hmax = np.full(W * H, -1.0); np.maximum.at(hmax, idx[ng], hag[ng]); hmax = hmax.reshape(H, W)
    hmin = np.full(W * H, 99.0); np.minimum.at(hmin, idx[ng], hag[ng]); hmin = hmin.reshape(H, W)
    roof = (n_ng >= NMIN) & (n_sg >= 0.75 * n_ng) & (n_ng >= 0.6 * n_all) & ((hmax - hmin) < 1.5) & (hmax >= 2.5)
    roof = ndi.binary_opening(roof, iterations=1) if CELL < 1.5 else roof; roof = ndi.binary_closing(roof, iterations=1)
    lab, nl = ndi.label(roof); T = from_origin(x0, y1, CELL, CELL); out = []
    if nl:
        areas = ndi.sum(roof, lab, range(1, nl + 1)) * CELL ** 2
        keep = np.zeros(nl + 1, bool); keep[1:] = (areas >= min_area) & (areas <= max_area); m = keep[lab]
        for geom, v in rasterio.features.shapes(lab.astype('int32'), mask=m, transform=T):
            out.append(dict(geom=shape(geom).simplify(CELL * 0.7), area=float(areas[int(v) - 1]),
                            height=round(float(np.median(hmax[lab == int(v)])), 1)))
    return out, n

def main(k, N):
    D = os.environ.get('R', 'out/palmdale_ca') + '/data'
    tiles = json.load(open(D + '/lidar_tiles.json')); done = set()
    for f in glob.glob(D + '/lidar_w*.jsonl'):
        for line in open(f):
            try: done.add(json.loads(line)['t'])
            except Exception: pass
    with open(f'{D}/lidar_w{k}.jsonl', 'a') as f:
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
