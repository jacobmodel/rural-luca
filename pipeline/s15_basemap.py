# Step 15. KENTUCKY-SPECIFIC (ortho). Web-map basemap from the 3-inch ortho: plan which web-mercator tiles to make
# (z12 county, z14 county, z15-16 search zone, z17 within 60 m of an address or footprint), then render them
# from the COG overviews into 4096 px sheets of 16x16 tiles (webp). Another state can skip this step: the site
# then shows only its other basemaps.
# usage: s15_basemap.py [threads]
# out: D/tile_plan.json, W/basemap/<z>_<X>_<Y>.webp, W/basemap_index.json
import json, math, os, sys, numpy as np, geopandas as gpd, rasterio, shapely
from rasterio.warp import reproject, Resampling
from rasterio.transform import from_origin
from shapely.geometry import box
from shapely import STRtree
from shapely.ops import unary_union
from PIL import Image
from concurrent.futures import ThreadPoolExecutor
from rlconfig import load, d, w
C = load()
R = 6378137.0; O = math.pi * R
def tb(z, x, y):
    s = 2 * O / 2 ** z; return box(-O + x * s, O - (y + 1) * s, -O + (x + 1) * s, O - y * s)
def tiles_for(geom, z):
    s = 2 * O / 2 ** z; x0, y0, x1, y1 = geom.bounds
    cand = [(x, y) for x in range(int((x0 + O) // s), int((x1 + O) // s) + 1) for y in range(int((O - y1) // s), int((O - y0) // s) + 1)]
    tr = STRtree([tb(z, x, y) for x, y in cand]); hit = tr.query(geom, predicate='intersects')
    return sorted({cand[i] for i in np.atleast_1d(hit).ravel()})
m = gpd.read_file(d(C, 'county.gpkg')).to_crs(3857).union_all()
z = gpd.read_file(d(C, 'zone.gpkg')).to_crs(3857).union_all()
a = gpd.read_file(d(C, 'addr_scored.gpkg')).to_crs(3857); b = gpd.read_file(d(C, 'bldg40_scored.gpkg')).to_crs(3857)
K = math.cos(math.radians(C.ortho.tile_plan_lat))
near = shapely.union_all(list(a.geometry.buffer(60 / K)) + list(b.centroid.buffer(60 / K)))
plan = {12: tiles_for(m.buffer(500), 12), 14: tiles_for(m, 14), 15: tiles_for(z, 15), 16: tiles_for(z, 16), 17: tiles_for(near, 17)}
for k, v in plan.items(): print(k, len(v), 'sheets', len({(x >> 4, y >> 4) for x, y in v}))
json.dump({str(k): v for k, v in plan.items()}, open(d(C, 'tile_plan.json'), 'w'))
# render
OR = gpd.read_file(d(C, 'meta', 'ortho_index.gpkg')).set_crs(C.ortho.index_crs_override, allow_override=True).to_crs(3857)
LV = {int(k): v for k, v in C.ortho.basemap_overview_levels.items()}   # overview level (0-based in rasterio: level k -> factor 2**(k+1))
jobs = []
for zz, ts in plan.items():
    st = {}
    for x, y in ts: st.setdefault((x >> 4, y >> 4), set()).add((x & 15, y & 15))
    jobs += [(zz, X, Y, sub) for (X, Y), sub in st.items()]
bd = w(C, 'basemap'); os.makedirs(bd, exist_ok=True)
def run(j):
    zz, X, Y, sub = j; out = f'{bd}/{zz}_{X}_{Y}.webp'
    if os.path.exists(out): return 0
    s = 2 * O / 2 ** zz; S = s * 16; x0 = -O + X * S; y1 = O - Y * S; res = s / 256
    dst = np.zeros((3, 4096, 4096), np.uint8); T = from_origin(x0, y1, res, res)
    planned = [box(x0 + sx * s, y1 - (sy + 1) * s, x0 + (sx + 1) * s, y1 - sy * s) for sx, sy in sub]
    U = unary_union(planned)
    for url in OR[OR.intersects(U)].aws_url:
        for _ in range(3):
            try:
                with rasterio.open('/vsicurl/' + url, overview_level=LV[zz]) as src:
                    tmp = np.zeros_like(dst)
                    reproject(rasterio.band(src, [1, 2, 3]), tmp, dst_transform=T, dst_crs='EPSG:3857', resampling=Resampling.bilinear, num_threads=2)
                    mm = tmp.max(0) > 0; dst[:, mm] = tmp[:, mm]
                break
            except Exception as e: err = e
        else: print('FAIL', url, err, flush=True)
    mask = np.zeros((16, 16), bool)
    for sx, sy in sub: mask[sy, sx] = True
    big = np.repeat(np.repeat(mask, 256, 0), 256, 1); dst[:, ~big] = 0
    aa = np.moveaxis(dst, 0, -1); alpha = (big & (aa.max(2) > 0)).astype(np.uint8) * 255
    Image.fromarray(np.dstack([aa, alpha]), 'RGBA').save(out, 'WEBP', quality=60, method=4)
    return os.path.getsize(out)
with ThreadPoolExecutor(int(sys.argv[1]) if len(sys.argv) > 1 else C.ortho.basemap_threads) as ex:
    tot = 0
    for i, sz in enumerate(ex.map(run, jobs)):
        tot += sz; print(i, len(jobs), round(tot / 1e6, 1), 'MB', flush=True)
idx = {}
for zz, X, Y, sub in jobs: idx[f'{zz}_{X}_{Y}'] = sorted(sx + 16 * sy for sx, sy in sub)
json.dump(idx, open(w(C, 'basemap_index.json'), 'w')); print('done')
