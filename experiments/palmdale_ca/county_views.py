"""County 2023 4-inch ortho (LARIAC7, served by LA County's public basemap) for each shown unit:
clean and with overlays, 1024 px, same square as the NAIP/lidar views.
usage: R=out/palmdale_ca python county_views.py <parcels.json> <outdir> [k N]
LARIAC_URL overrides the tile template (from web map 34224d8a27c142cf825c4187185c33fe)."""
import json, os, sys, io, math, time, concurrent.futures as cf
import numpy as np, pandas as pd, geopandas as gpd, requests
from PIL import Image, ImageDraw, ImageFilter
from shapely.geometry import box
from pyproj import Transformer
U = 32611; R = os.environ.get('R', 'out/palmdale_ca'); PX = 1024
URL = os.environ.get('LARIAC_URL') or 'https://svc.pictometry.com/Image/BCC27E3E-766E-CE0B-7D11-AA4760AC43ED/wmts/PICT-LARIAC7--KCrSFBeqgG/default/GoogleMapsCompatible/{z}/{x}/{y}.png'
to_ll = Transformer.from_crs(U, 4326, always_xy=True); to_m = Transformer.from_crs(U, 3857, always_xy=True)
S = requests.Session(); S.headers['User-Agent'] = 'rural-luca/1.0'
E0 = 20037508.342789244

def tile(z, x, y):
    for t in range(5):
        try:
            r = S.get(URL.format(z=z, x=x, y=y), timeout=30)
            if r.status_code == 200: return Image.open(io.BytesIO(r.content)).convert('RGB')
            if r.status_code == 404: return None
        except Exception: pass
        time.sleep(1 + 2 * t)
    return None

def ortho(b, pool):
    """Square UTM box b -> PX x PX image, resampled from web-mercator tiles."""
    lat = to_ll.transform((b[0] + b[2]) / 2, (b[1] + b[3]) / 2)[1]
    need = (b[2] - b[0]) / PX
    z = min(20, math.ceil(math.log2(2 * E0 / 256 * math.cos(math.radians(lat)) / need)))
    # grid of output pixel centres in UTM -> mercator
    xs = b[0] + (np.arange(PX) + .5) * (b[2] - b[0]) / PX; ys = b[3] - (np.arange(PX) + .5) * (b[3] - b[1]) / PX
    X, Y = np.meshgrid(xs, ys); mx, my = to_m.transform(X, Y)
    n = 2 ** z; ts = 2 * E0 / n
    px = (mx + E0) / ts * 256; py = (E0 - my) / ts * 256
    tx0, tx1 = int(px.min() // 256), int(px.max() // 256); ty0, ty1 = int(py.min() // 256), int(py.max() // 256)
    keys = [(x, y) for x in range(tx0, tx1 + 1) for y in range(ty0, ty1 + 1)]
    tiles = dict(zip(keys, pool.map(lambda k: tile(z, *k), keys)))
    M = np.zeros(((ty1 - ty0 + 1) * 256, (tx1 - tx0 + 1) * 256, 3), np.uint8)
    for (x, y), im in tiles.items():
        if im is not None: M[(y - ty0) * 256:(y - ty0 + 1) * 256, (x - tx0) * 256:(x - tx0 + 1) * 256] = np.asarray(im)
    # bilinear sample
    u = px - tx0 * 256 - .5; v = py - ty0 * 256 - .5
    u0 = np.clip(np.floor(u).astype(int), 0, M.shape[1] - 2); v0 = np.clip(np.floor(v).astype(int), 0, M.shape[0] - 2)
    fu = np.clip(u - u0, 0, 1)[..., None]; fv = np.clip(v - v0, 0, 1)[..., None]
    out = (M[v0, u0] * (1 - fu) * (1 - fv) + M[v0, u0 + 1] * fu * (1 - fv) + M[v0 + 1, u0] * (1 - fu) * fv + M[v0 + 1, u0 + 1] * fu * fv)
    return Image.fromarray(out.round().astype(np.uint8)), z

def draw(im, b, L):
    im = im.copy(); d = ImageDraw.Draw(im); s = PX / (b[2] - b[0]); k = PX / 512
    T = lambda x, y: ((x - b[0]) * s, (b[3] - y) * s)
    def poly(g, col, w):
        for p in getattr(g, 'geoms', [g]):
            if p.geom_type == 'Polygon': d.line([T(*c) for c in p.exterior.coords], fill=col, width=round(w * k), joint='curve')
    for g in L['parcel']: poly(g, (255, 255, 255), 2)
    for g in L['outl']: poly(g, (255, 214, 0), 2)
    for g in L['lnew']: poly(g, (255, 0, 200), 3)
    r = 5 * k
    for g in L['fema']:
        x, y = T(g.x, g.y); d.ellipse([x - r, y - r, x + r, y + r], outline=(255, 120, 0), width=round(3 * k))
    for g in L['addr']:
        x, y = T(g.x, g.y); d.rectangle([x - r, y - r, x + r, y + r], fill=(0, 220, 255), outline=(0, 0, 0), width=2)
    return im

def main(pj, outdir, k=0, N=1):
    os.makedirs(outdir, exist_ok=True)
    Q = [p for p in json.load(open(pj)) if p.get('sh') is not None or os.environ.get('ALL')][k::N]
    smp = pd.read_csv(R + '/work/sample.csv', dtype={'ain': str}).set_index('key')
    P = gpd.read_parquet(R + '/data/parcels.parquet').to_crs(U).set_index('AIN')
    c = gpd.read_parquet(R + '/work/cams_p.parquet').to_crs(U); o = gpd.read_parquet(R + '/work/outlines_p.parquet').to_crs(U)
    f = gpd.read_parquet(R + '/work/fema_p.parquet').to_crs(U); f = f[f.res]
    ln = gpd.read_parquet(R + '/work/lidar_new.parquet').to_crs(U)
    pool = cf.ThreadPoolExecutor(6)
    for p in Q:
        fn = f"{outdir}/{p['key']}.webp"
        if os.path.exists(fn): continue
        g = P.loc[[smp.loc[p['key'], 'ain']]].geometry.iloc[0]; x0, y0, x1, y1 = g.bounds
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2; h = min(max(x1 - x0, y1 - y0) / 2 + 15, 160); h = max(h, 45)
        b = (cx - h, cy - h, cx + h, cy + h); bx = box(*b)
        L = dict(parcel=[g], outl=list(o.geometry.iloc[o.sindex.query(bx)]), lnew=list(ln.geometry.iloc[ln.sindex.query(bx)]),
                 fema=list(f.geometry.iloc[f.sindex.query(bx)].representative_point()), addr=list(c.geometry.iloc[c.sindex.query(bx)]))
        a, z = ortho(b, pool); a = a.filter(ImageFilter.UnsharpMask(radius=1.2, percent=40, threshold=3))
        W = Image.new('RGB', (PX * 2 + 8, PX), 'white'); W.paste(a, (0, 0)); W.paste(draw(a, b, L), (PX + 8, 0))
        W.save(fn, quality=74, method=5)
        json.dump(dict(key=p['key'], z=z, m_per_px=round(2 * h / PX, 3)), open(fn[:-5] + '.json', 'w'))
        print(p['key'], z, flush=True)

if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2], *map(int, sys.argv[3:5]))
