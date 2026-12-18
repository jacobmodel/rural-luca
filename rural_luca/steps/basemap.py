"""Kentucky only (ortho). Web-map basemap from the 3-inch ortho: plan the web-mercator tiles (z12 county, z14 county,
z15-16 search zone, z17 within 60 m of an address or footprint), then render them from the COG overviews into 4096 px
sheets of 16x16 tiles (webp), `ortho.basemap_threads` sheets at a time. Sheets already written are skipped.
out: D/tile_plan.json, W/basemap/<z>_<X>_<Y>.webp, W/basemap_index.json
"""
import json, math, os

import numpy as np

R = 6378137.0; O = math.pi * R


def tile_box(z, x, y):
    from shapely.geometry import box
    s = 2 * O / 2 ** z; return box(-O + x * s, O - (y + 1) * s, -O + (x + 1) * s, O - y * s)


def tiles_for(geom, z):
    """Web-mercator tiles (x, y) at zoom z that touch geom (EPSG:3857)."""
    from shapely import STRtree
    s = 2 * O / 2 ** z; x0, y0, x1, y1 = geom.bounds
    cand = [(x, y) for x in range(int((x0 + O) // s), int((x1 + O) // s) + 1) for y in range(int((O - y1) // s), int((O - y0) // s) + 1)]
    hit = STRtree([tile_box(z, x, y) for x, y in cand]).query(geom, predicate='intersects')
    return sorted({cand[i] for i in np.atleast_1d(hit).ravel()})


def render(job, OR, levels, out_dir):
    """One 16x16-tile sheet from the ortho overviews; 0 if it exists already, else its size in bytes."""
    import rasterio
    from PIL import Image
    from rasterio.transform import from_origin
    from rasterio.warp import reproject, Resampling
    from shapely.geometry import box
    from shapely.ops import unary_union
    zz, X, Y, sub = job; out = f'{out_dir}/{zz}_{X}_{Y}.webp'
    if os.path.exists(out): return 0
    s = 2 * O / 2 ** zz; S = s * 16; x0 = -O + X * S; y1 = O - Y * S; res = s / 256
    dst = np.zeros((3, 4096, 4096), np.uint8); T = from_origin(x0, y1, res, res)
    U = unary_union([box(x0 + sx * s, y1 - (sy + 1) * s, x0 + (sx + 1) * s, y1 - sy * s) for sx, sy in sub])
    for url in OR[OR.intersects(U)].aws_url:
        for _ in range(3):
            try:
                with rasterio.open('/vsicurl/' + url, overview_level=levels[zz]) as src:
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


def run(C):
    import geopandas as gpd, shapely
    from concurrent.futures import ThreadPoolExecutor
    m = gpd.read_file(C.d('county.gpkg')).to_crs(3857).union_all()
    z = gpd.read_file(C.d('zone.gpkg')).to_crs(3857).union_all()
    a = gpd.read_file(C.d('addr_scored.gpkg')).to_crs(3857); b = gpd.read_file(C.d('bldg40_scored.gpkg')).to_crs(3857)
    K = math.cos(math.radians(C.ortho.tile_plan_lat))
    near = shapely.union_all(list(a.geometry.buffer(60 / K)) + list(b.centroid.buffer(60 / K)))
    plan = {12: tiles_for(m.buffer(500), 12), 14: tiles_for(m, 14), 15: tiles_for(z, 15), 16: tiles_for(z, 16), 17: tiles_for(near, 17)}
    for k, v in plan.items(): print(k, len(v), 'sheets', len({(x >> 4, y >> 4) for x, y in v}))
    json.dump({str(k): v for k, v in plan.items()}, open(C.d('tile_plan.json'), 'w'))
    OR = gpd.read_file(C.d('meta', 'ortho_index.gpkg')).set_crs(C.ortho.index_crs_override, allow_override=True).to_crs(3857)
    LV = {int(k): v for k, v in C.ortho.basemap_overview_levels.items()}   # rasterio overview level k = factor 2**(k+1)
    jobs = []
    for zz, ts in plan.items():
        st = {}
        for x, y in ts: st.setdefault((x >> 4, y >> 4), set()).add((x & 15, y & 15))
        jobs += [(zz, X, Y, sub) for (X, Y), sub in st.items()]
    bd = C.w('basemap'); os.makedirs(bd, exist_ok=True); tot = 0
    with ThreadPoolExecutor(C.ortho.basemap_threads) as ex:
        for i, sz in enumerate(ex.map(lambda j: render(j, OR, LV, bd), jobs)):
            tot += sz; print(i, len(jobs), round(tot / 1e6, 1), 'MB', flush=True)
    json.dump({f'{zz}_{X}_{Y}': sorted(sx + 16 * sy for sx, sy in sub) for zz, X, Y, sub in jobs}, open(C.w('basemap_index.json'), 'w'))
