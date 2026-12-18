"""LA County 2023 ortho basemap tiles for the pilot area, packed 16x16 into sheets: out/{z}_{X}_{Y}.webp + index json."""
import json, os, sys, io, math, time, concurrent.futures as cf
import numpy as np, geopandas as gpd, requests
from PIL import Image
from shapely.geometry import box
sys.path.insert(0, os.path.dirname(__file__)); from county_views import tile
area = gpd.read_file(sys.argv[1]).to_crs(3857).buffer(400).union_all()
out = sys.argv[2]; Z = list(map(int, sys.argv[3].split(','))); os.makedirs(out, exist_ok=True)
E0 = 20037508.342789244; idx = {}
pool = cf.ThreadPoolExecutor(16)
for z in Z:
    n = 2 ** z; ts = 2 * E0 / n; x0, y0, x1, y1 = area.bounds
    T = [(x, y) for x in range(int((x0 + E0) // ts), int((x1 + E0) // ts) + 1) for y in range(int((E0 - y1) // ts), int((E0 - y0) // ts) + 1)
         if area.intersects(box(-E0 + x * ts, E0 - (y + 1) * ts, -E0 + (x + 1) * ts, E0 - y * ts))]
    print(z, len(T), flush=True)
    ims = dict(zip(T, pool.map(lambda t: tile(z, *t), T)))
    sheets = {}
    for (x, y), im in ims.items():
        if im is None: continue
        if np.asarray(im).max() == 0: continue
        sheets.setdefault((x >> 4, y >> 4), []).append((x, y, im))
    for (X, Y), L in sheets.items():
        S = Image.new('RGB', (4096, 4096)); ids = []
        for x, y, im in L: S.paste(im, ((x & 15) * 256, (y & 15) * 256)); ids.append((x & 15) + 16 * (y & 15))
        # crop unused rows/cols is not done: offsets must stay fixed
        S.save(f'{out}/{z}_{X}_{Y}.webp', quality=70, method=5); idx[f'{z}_{X}_{Y}'] = sorted(ids)
    json.dump(idx, open(f'{out}/index.json', 'w'))
print('done', sum(len(v) for v in idx.values()))
