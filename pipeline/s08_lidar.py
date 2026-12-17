# Step 8. KENTUCKY-SPECIFIC INPUT, general method. Lidar roofs from KyFromAbove Phase 3 COPC point clouds.
# Runs in the PDAL environment (envs/pdal.yml). Native CRS EPSG:3089 (US survey ft); thresholds in metres.
#
# Roof rule, per 1 m cell (unchanged from the pilot):
#   ground = lowest class-2 return in the cell, gaps filled from the nearest ground cell, 3x3 median;
#   non-ground points 2-25 m above ground (classes 7 and 18, noise, dropped);
#   roof cell if >=3 non-ground points, >=75% of them single-return, non-ground >=60% of all points,
#   height spread within the cell <1.5 m and max height >=2.5 m;
#   one opening + one closing; connected cells 30-3000 m2 kept; polygons simplified at 0.7 m.
# Each work tile is read with a 100 ft pad and keeps roofs whose centroid falls in the unpadded tile.
#
# usage: s08_lidar.py k N    (worker k of N; appends to D/lidar_w{k}.jsonl and skips tiles already done)
# out:   D/lidar_w{k}.jsonl, one line per tile: {t: tile index, n: points read, b: [{g: geojson, a: area m2, h: height m}]}
# Another state: replace files() with a 3DEP EPT/COPC reader (TODO, see README).
import os, sys, json, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pdal
from scipy import ndimage as ndi
import rasterio.features
from rasterio.transform import from_origin
from shapely.geometry import shape, box, mapping
from shapely.affinity import scale as sscale
from rlconfig import load, d
C = load(); LC = C.lidar
if LC.source != 'kyfromabove_phase3':
    # TODO (other states): USGS 3DEP lidar from the public bucket s3://usgs-lidar-public/<project>/ept.json
    # (Entwine EPT, web mercator) or the 3DEP COPC tiles. Replace files() and the readers.copc stage with
    # readers.ept, and convert units with the dataset's CRS (EPT is EPSG:3857: scale by cos(latitude), as
    # experiments/mcdowell_wv/lidar_bldg.py does). That script ran this same roof rule on 3DEP EPT in West
    # Virginia; nothing here has been tested on 3DEP.
    raise NotImplementedError(f'lidar source {LC.source!r}: only kyfromabove_phase3 is implemented')
FT = C.M_PER_UNIT; U = LC.copc_url; G = LC.grid
CELL = 1.0  # m
NAMES = set(json.load(open(d(C, 'pc_names.json'))))
def files(x0, y0, x1, y1):   # only tiles that exist in the Phase 3 index (some edge tiles fall outside Kentucky)
    return [U.format(LC.name_row0 - j, i - LC.name_col0) for i in range(int(x0 // G), int(x1 // G) + 1) for j in range(int(y0 // G), int(y1 // G) + 1)
            if 'N{:03d}E{:03d}'.format(LC.name_row0 - j, i - LC.name_col0) in NAMES]
def detect(x0, y0, x1, y1, min_area=30, max_area=3000):   # bounds in proj units
    if not files(x0, y0, x1, y1): return [], dict(n=0)
    rd = [{"type": "readers.copc", "filename": f, "bounds": f"([{x0},{x1}],[{y0},{y1}])", "threads": 2} for f in files(x0, y0, x1, y1)]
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
def run_tile(i, tiles, f):
    PAD = LC.pad; x0, y0, x1, y1 = tiles[i]; B, info = detect(x0 - PAD, y0 - PAD, x1 + PAD, y1 + PAD); core = box(x0, y0, x1, y1)
    keep = [dict(g=mapping(b['geom']), a=round(b['area'], 1), h=b['height']) for b in B if core.contains(b['geom'].centroid)]
    f.write(json.dumps(dict(t=i, n=(info or {}).get('n', 0), b=keep)) + '\n'); f.flush()
if __name__ == '__main__':
    tiles = json.load(open(d(C, 'lidar_tiles.json'))); k, N = int(sys.argv[1]), int(sys.argv[2]); out = d(C, f'lidar_w{k}.jsonl')
    done = set()
    if os.path.exists(out):
        for l in open(out):
            try: done.add(json.loads(l)['t'])
            except Exception: pass
    with open(out, 'a') as f:
        for i in range(k, len(tiles), N):
            if i in done: continue
            run_tile(i, tiles, f)
    print('worker', k, 'done')
