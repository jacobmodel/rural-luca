"""Three views per lead parcel: NAIP 2024 (clean), NAIP with overlays, 2023 lidar height with overlays.
usage: R=out/palmdale_ca PDAL_PYTHON=... python views.py <keys.csv> <outdir>   keys.csv: key,ain,lead
The lidar panel runs ndsm.py under PDAL_PYTHON, a Python with PDAL (envs/pdal.yml)."""
import json, os, sys, io
import numpy as np, pandas as pd, geopandas as gpd, rasterio
from rasterio.windows import from_bounds
from rasterio.warp import transform_bounds
from PIL import Image, ImageDraw, ImageFilter
U = 32611; R = os.environ.get('R', 'out/palmdale_ca'); PX = 512

def naip_items(bbox):
    import planetary_computer as pc
    from pystac_client import Client
    c = Client.open('https://planetarycomputer.microsoft.com/api/stac/v1', modifier=pc.sign_inplace)
    it = list(c.search(collections=['naip'], bbox=bbox, query={'naip:year': {'eq': '2024'}, 'naip:state': {'eq': 'ca'}}).items())
    return gpd.GeoDataFrame([dict(href=i.assets['image'].href, geometry=__import__('shapely.geometry', fromlist=['x']).shape(i.geometry)) for i in it], crs=4326).to_crs(U)

def naip(items, b):
    from shapely.geometry import box
    img = np.zeros((3, PX, PX), np.uint8)
    for h in items[items.intersects(box(*b))].href:
        with rasterio.open(h) as s:
            bb = transform_bounds(U, s.crs, *b)
            a = s.read([1, 2, 3], window=from_bounds(*bb, s.transform), out_shape=(3, PX, PX), boundless=True, fill_value=0,
                       resampling=rasterio.enums.Resampling.cubic)
        m = (img.sum(0) == 0) & (a.sum(0) > 0); img[:, m] = a[:, m]
    im = Image.fromarray(img.transpose(1, 2, 0)).filter(ImageFilter.UnsharpMask(radius=2, percent=80, threshold=2))
    return im

def lidar(b):
    import subprocess
    out = subprocess.run([os.environ.get('PDAL_PYTHON', 'python'), os.path.join(os.path.dirname(os.path.abspath(__file__)), 'ndsm.py'), *map(str, b), str(PX)], capture_output=True, check=True, env={k: v for k, v in os.environ.items() if 'PROJ' not in k and 'GDAL' not in k}).stdout
    return Image.open(io.BytesIO(out)).convert('RGB')

def draw(im, b, layers):
    im = im.copy(); d = ImageDraw.Draw(im); s = PX / (b[2] - b[0])
    T = lambda x, y: ((x - b[0]) * s, (b[3] - y) * s)
    def poly(g, col, w):
        for p in getattr(g, 'geoms', [g]):
            if p.geom_type == 'Polygon': d.line([T(*c) for c in p.exterior.coords], fill=col, width=w)
    for g in layers['parcel']: poly(g, (255, 255, 255), 2)
    for g in layers['outl']: poly(g, (255, 214, 0), 2)
    for g in layers['lnew']: poly(g, (255, 0, 200), 3)
    for g in layers['fema']:
        x, y = T(g.x, g.y); d.ellipse([x - 5, y - 5, x + 5, y + 5], outline=(255, 120, 0), width=3)
    for g in layers['addr']:
        x, y = T(g.x, g.y); d.rectangle([x - 5, y - 5, x + 5, y + 5], fill=(0, 220, 255), outline=(0, 0, 0))
    return im

def main(keys, outdir):
    os.makedirs(outdir, exist_ok=True)
    K = pd.read_csv(keys, dtype=str)
    P = gpd.read_parquet(R + '/data/parcels.parquet').to_crs(U).set_index('AIN')
    c = gpd.read_parquet(R + '/work/cams_p.parquet'); o = gpd.read_parquet(R + '/work/outlines_p.parquet')
    f = gpd.read_parquet(R + '/work/fema_p.parquet'); f = f[f.res]
    ln = gpd.read_parquet(R + '/work/lidar_new.parquet') if os.path.exists(R + '/work/lidar_new.parquet') else o.iloc[:0]
    allb = P.loc[P.index.isin(K.ain)].total_bounds; items = naip_items(list(transform_bounds(U, 4326, *allb)))
    for _, k in K.iterrows():
        fn = f'{outdir}/{k.key}.webp'
        if os.path.exists(fn): continue
        g = P.loc[[k.ain]].geometry.iloc[0]; x0, y0, x1, y1 = g.bounds
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2; h = min(max(x1 - x0, y1 - y0) / 2 + 15, 160); h = max(h, 45)
        b = (cx - h, cy - h, cx + h, cy + h)
        from shapely.geometry import box; bx = box(*b)
        lay = dict(parcel=[x for x in P.geometry.iloc[P.sindex.query(bx)]], outl=list(o.geometry.iloc[o.sindex.query(bx)]),
                   lnew=list(ln.geometry.iloc[ln.sindex.query(bx)]) if len(ln) else [],
                   fema=list(f.geometry.iloc[f.sindex.query(bx)].representative_point()), addr=list(c.geometry.iloc[c.sindex.query(bx)]))
        lay['parcel'] = [g] + [p for p in lay['parcel'] if not p.equals(g)][:0]
        a = naip(items, b); bimg = draw(a, b, lay); li = draw(lidar(b), b, dict(lay, fema=[], addr=[]))
        W = Image.new('RGB', (PX * 3 + 16, PX), 'white'); W.paste(a, (0, 0)); W.paste(bimg, (PX + 8, 0)); W.paste(li, (2 * PX + 16, 0))
        W.save(fn, quality=82)
        json.dump(dict(key=k.key, ain=k.ain, lead=k.lead, bounds=b, m_per_px=round(2 * h / PX, 3)), open(fn[:-5] + '.json', 'w'))
        print(k.key, flush=True)

if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
