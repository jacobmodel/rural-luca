"""Lidar roofs from KyFromAbove Phase 3 COPC point clouds, one work tile at a time. Runs in the PDAL environment
(envs/pdal.yml): needs numpy, scipy, rasterio, shapely and PDAL's Python bindings, nothing else from this package
but the config. Native CRS EPSG:3089 (US survey ft); thresholds in metres.

Roof rule, per 1 m cell (unchanged from the pilot):
  ground = lowest class-2 return in the cell, gaps filled from the nearest ground cell, 3x3 median;
  non-ground points 2-25 m above ground (classes 7 and 18, noise, dropped);
  roof cell if >=3 non-ground points, >=75% of them single-return, non-ground >=60% of all points,
  height spread within the cell <1.5 m and max height >=2.5 m;
  one opening + one closing; connected cells 30-3000 m2 kept; polygons simplified at 0.7 m.
Each work tile is read with a `pad` margin and keeps the roofs whose centroid falls in the unpadded tile.

usage: python -m rural_luca.lidar_worker <config.resolved.json> w|f k N
  w: tiles k, k+N, ... of D/lidar_tiles.json -> D/lidar_w{k}.jsonl
  f: share k of W/lidar_missing_idx.json     -> D/lidar_f{k}.jsonl
Tiles already in any D/lidar_*.jsonl are skipped, so a stopped worker can be restarted.
out line: {t: tile index, n: points read, b: [{g: geojson, a: area m2, h: height m}]}
"""
import glob, json, sys

import numpy as np

from .config import load_resolved
from .geo import ky_tile_name, ky_tiles

CELL = 1.0  # m


def done_tiles(C):
    done = set()
    for f in glob.glob(C.d('lidar_[wf]*.jsonl')):
        for line in open(f):
            try: done.add(json.loads(line)['t'])
            except Exception: pass
    return done


def detect(C, names, x0, y0, x1, y1, min_area=30, max_area=3000):
    """Roof polygons (proj units) in a box (proj units): [{geom, area m2, height m}], {n: points}."""
    import pdal
    import rasterio.features
    from rasterio.transform import from_origin
    from scipy import ndimage as ndi
    from shapely.affinity import scale as sscale
    from shapely.geometry import shape
    L = C.lidar; FT = C.M_PER_UNIT
    files = [L.copc_url.format(r, c) for r, c in ky_tiles((x0, y0, x1, y1), L.grid, L.name_row0, L.name_col0) if ky_tile_name(r, c) in names]
    if not files: return [], dict(n=0)
    rd = [{"type": "readers.copc", "filename": f, "bounds": f"([{x0},{x1}],[{y0},{y1}])", "threads": 2} for f in files]
    P = pdal.Pipeline(json.dumps({"pipeline": rd + [{"type": "filters.range", "limits": "Classification![7:7],Classification![18:18]"}]})); n = P.execute()
    if n == 0: return [], None
    a = np.concatenate(P.arrays)
    X = a['X'] * FT; Y = a['Y'] * FT; Z = a['Z'] * FT; mx0, my0, mx1, my1 = x0 * FT, y0 * FT, x1 * FT, y1 * FT
    W = int(np.ceil((mx1 - mx0) / CELL)); H = int(np.ceil((my1 - my0) / CELL))
    c = np.clip(((X - mx0) / CELL).astype(int), 0, W - 1); r = np.clip(((my1 - Y) / CELL).astype(int), 0, H - 1)
    gr = a['Classification'] == 2
    gz = np.full(W * H, np.inf); np.minimum.at(gz, (r * W + c)[gr], Z[gr]); gz = gz.reshape(H, W)
    miss = ~np.isfinite(gz)
    if miss.all(): return [], dict(n=n)
    ii = ndi.distance_transform_edt(miss, return_distances=False, return_indices=True)
    gz = gz[ii[0], ii[1]]; gz = ndi.median_filter(gz, 3)
    hag = Z - gz[r, c]; ng = (a['Classification'] != 2) & (hag > 2.0) & (hag < 25)
    single = (a['NumberOfReturns'] == 1); idx = r * W + c
    def acc(m): return np.bincount(idx[m], minlength=W * H).reshape(H, W)
    n_all = acc(np.ones_like(ng)); n_ng = acc(ng); n_sg = acc(ng & single)
    hmax = np.full(W * H, -1.0); np.maximum.at(hmax, idx[ng], hag[ng]); hmax = hmax.reshape(H, W)
    hmin = np.full(W * H, 99.0); np.minimum.at(hmin, idx[ng], hag[ng]); hmin = hmin.reshape(H, W)
    roof = (n_ng >= 3) & (n_sg >= 0.75 * n_ng) & (n_ng >= 0.6 * n_all) & ((hmax - hmin) < 1.5) & (hmax >= 2.5)
    roof = ndi.binary_opening(roof, iterations=1); roof = ndi.binary_closing(roof, iterations=1)
    lab, nl = ndi.label(roof); T = from_origin(mx0, my1, CELL, CELL); out = []
    if nl:
        areas = ndi.sum(roof, lab, range(1, nl + 1)) * CELL ** 2
        keep = np.zeros(nl + 1, bool); keep[1:] = (areas >= min_area) & (areas <= max_area); m = keep[lab]
        for geom, v in rasterio.features.shapes(lab.astype('int32'), mask=m, transform=T):
            g = sscale(shape(geom).simplify(CELL * 0.7), 1 / FT, 1 / FT, origin=(0, 0))
            out.append(dict(geom=g, area=float(areas[int(v) - 1]), height=round(float(np.median(hmax[lab == int(v)])), 1)))
    return out, dict(n=int(n))


def run_tile(C, names, i, tiles, f):
    from shapely.geometry import box, mapping
    pad = C.lidar.pad; x0, y0, x1, y1 = tiles[i]
    B, info = detect(C, names, x0 - pad, y0 - pad, x1 + pad, y1 + pad); core = box(x0, y0, x1, y1)
    keep = [dict(g=mapping(b['geom']), a=round(b['area'], 1), h=b['height']) for b in B if core.contains(b['geom'].centroid)]
    f.write(json.dumps(dict(t=i, n=(info or {}).get('n', 0), b=keep)) + '\n'); f.flush()


def main(cfg, mode, k, N):
    C = load_resolved(cfg)
    if C.lidar.source != 'kyfromabove_phase3':
        raise NotImplementedError(f'lidar source {C.lidar.source!r}: only kyfromabove_phase3 is implemented')
    tiles = json.load(open(C.d('lidar_tiles.json'))); names = set(json.load(open(C.d('pc_names.json'))))
    todo = range(k, len(tiles), N) if mode == 'w' else json.load(open(C.w('lidar_missing_idx.json')))[k::N]
    done = done_tiles(C)
    with open(C.d(f'lidar_{mode}{k}.jsonl'), 'a') as f:
        for i in todo:
            if i not in done: run_tile(C, names, i, tiles, f)
    print('worker', mode, k, 'done', flush=True)


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4]))
