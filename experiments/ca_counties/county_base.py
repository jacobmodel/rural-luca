"""Map basemap: the county orthophoto (CFG['ortho']) as 256 px web-mercator tiles, packed 16 x 16 into sheets
$R/site/base/{z}_{X}_{Y}.webp, with the index $R/site/data/base.json ({sheet: [cell numbers]}).
Zooms 13 to 15 cover the pilot area (400 m margin); zoom 16 only tiles within 300 m of a footprint or address point.
Tiles are cut from 1024 px exports of the county's map or image service, 4 x 4 tiles at a time.
usage: COUNTY=napa python county_base.py"""
import io, json, os, sys, concurrent.futures as cf
import numpy as np, geopandas as gpd, pandas as pd
from PIL import Image
from shapely.geometry import box
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import p, ortho

E0 = 20037508.342789244
out = p('site', 'base'); os.makedirs(out, exist_ok=True); os.makedirs(p('site', 'data'), exist_ok=True)
area = gpd.read_file(p('data', 'area.geojson')).to_crs(3857).buffer(400).union_all()
near = pd.concat([gpd.read_parquet(p('data', n + '.parquet')).to_crs(3857).geometry.centroid for n in ('outlines', 'addr')])
near = gpd.GeoDataFrame(geometry=near.buffer(300).values, crs=3857)


def tb(z, x, y):
    ts = 2 * E0 / 2 ** z; return box(-E0 + x * ts, E0 - (y + 1) * ts, -E0 + (x + 1) * ts, E0 - y * ts)


def chunk(z, cx, cy):
    """4 x 4 tiles with top-left tile (cx, cy) -> {(x, y): image}."""
    ts = 2 * E0 / 2 ** z; b = (-E0 + cx * ts, E0 - (cy + 4) * ts, -E0 + (cx + 4) * ts, E0 - cy * ts)
    im = ortho(b, 1024, 3857)
    return {(cx + i, cy + j): im.crop((i * 256, j * 256, i * 256 + 256, j * 256 + 256)) for i in range(4) for j in range(4)}


def clear_nodata(S):
    """Black no-data edges (outside the photo) become transparent."""
    a = np.asarray(S.convert('RGB')); al = np.where(a.max(axis=2) < 4, 0, 255).astype(np.uint8)
    return Image.fromarray(np.dstack([a, al]), 'RGBA')


if len(sys.argv) > 1 and sys.argv[1] == 'clear':      # fix sheets already made: python county_base.py clear
    import glob
    for f in glob.glob(f'{out}/*.webp'): clear_nodata(Image.open(f)).save(f, quality=68, method=5)
    sys.exit()

idx = {}
pool = cf.ThreadPoolExecutor(6)
for z in (13, 14, 15, 16):
    ts = 2 * E0 / 2 ** z; x0, y0, x1, y1 = area.bounds
    T = [(x, y) for x in range(int((x0 + E0) // ts), int((x1 + E0) // ts) + 1) for y in range(int((E0 - y1) // ts), int((E0 - y0) // ts) + 1)
         if area.intersects(tb(z, x, y))]
    if z == 16:
        G = gpd.GeoDataFrame(geometry=[tb(z, x, y) for x, y in T], crs=3857)
        keep = set(gpd.sjoin(G, near, predicate='intersects').index); T = [t for i, t in enumerate(T) if i in keep]
    want = set(T); chunks = sorted({(x // 4 * 4, y // 4 * 4) for x, y in T})
    tiles = {}
    for d in pool.map(lambda c: chunk(z, *c), chunks): tiles.update({k: v for k, v in d.items() if k in want})
    sheets = {}
    for (x, y), im in tiles.items():
        a = np.asarray(im)
        if a.min() > 245 or a.max() < 10: continue          # blank (outside the photo)
        sheets.setdefault((x >> 4, y >> 4), []).append((x, y, im))
    for (X, Y), L in sheets.items():
        S = Image.new('RGB', (4096, 4096)); ids = []
        for x, y, im in L: S.paste(im, ((x & 15) * 256, (y & 15) * 256)); ids.append((x & 15) + 16 * (y & 15))
        S = clear_nodata(S)
        S.save(f'{out}/{z}_{X}_{Y}.webp', quality=68, method=5); idx[f'{z}_{X}_{Y}'] = sorted(ids)
    print(z, len(T), 'tiles,', len(sheets), 'sheets', flush=True)
json.dump(idx, open(p('site', 'data', 'base.json'), 'w'))
print('done', sum(len(v) for v in idx.values()), 'tiles')
