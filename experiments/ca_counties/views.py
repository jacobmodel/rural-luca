"""Views of each checked parcel, all of the same square (common.view_box):
  work/views/<key>.webp   1552 x 512: NAIP May 2024 | NAIP with overlays | lidar height with overlays (x = 0, 520, 1040)
  work/cviews/<key>.webp  2056 x 1024: county orthophoto (CFG['ortho']) | the same with overlays (x = 0, 1032)
Overlays: white = parcel; yellow = building footprints; magenta = lidar roofs with no footprint;
orange rings = FEMA residential structures; cyan squares = county residential address points (current);
red squares = address points marked destroyed by a fire (Napa).
Lidar panel: hillshade of the surface model; grey = ground; orange to brown = lidar-classified buildings (darker = taller);
light to dark green = vegetation 1 to 3 m, 3 to 10 m, taller. Raster lidar (Marin) uses the county surfaces;
point-cloud lidar (Napa) runs lidar_panel.py under the PDAL Python ($PDAL_PY).
usage: COUNTY=napa python views.py [workers=6]"""
import io, json, os, subprocess, sys, tempfile, concurrent.futures as cf
import numpy as np, pandas as pd, geopandas as gpd, rasterio
from rasterio.windows import from_bounds
from rasterio.warp import transform_bounds
from PIL import Image, ImageDraw, ImageFilter
from scipy import ndimage as ndi
from shapely.geometry import box
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import p, U, CFG, view_box, ortho as c_ortho
from lidar_roofs import surf, FT
PDAL_PY = os.environ.get('PDAL_PY', os.path.expanduser('~/micromamba/envs/pdal/bin/python'))

PX = 512


def naip_items(bbox):
    import planetary_computer as pc
    from pystac_client import Client
    from shapely.geometry import shape
    c = Client.open('https://planetarycomputer.microsoft.com/api/stac/v1', modifier=pc.sign_inplace)
    it = list(c.search(collections=['naip'], bbox=bbox, query={'naip:year': {'eq': '2024'}, 'naip:state': {'eq': 'ca'}}).items())
    return gpd.GeoDataFrame([dict(href=i.assets['image'].href, geometry=shape(i.geometry)) for i in it], crs=4326).to_crs(U)


def naip(items, b):
    img = np.zeros((3, PX, PX), np.uint8)
    for h in items[items.intersects(box(*b))].href:
        with rasterio.open(h) as s:
            bb = transform_bounds(U, s.crs, *b)
            a = s.read([1, 2, 3], window=from_bounds(*bb, s.transform), out_shape=(3, PX, PX), boundless=True, fill_value=0,
                       resampling=rasterio.enums.Resampling.cubic)
        m = (img.sum(0) == 0) & (a.sum(0) > 0); img[:, m] = a[:, m]
    return Image.fromarray(img.transpose(1, 2, 0)).filter(ImageFilter.UnsharpMask(radius=2, percent=80, threshold=2))


def lidar(b):
    if CFG['lidar']['kind'] == 'ept':
        for attempt in range(4):
            with tempfile.NamedTemporaryFile(suffix='.png') as t:
                r = subprocess.run([PDAL_PY, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'lidar_panel.py'), *map(str, b), str(PX), t.name],
                                   capture_output=True)
                if r.returncode == 0: return Image.open(t.name).convert('RGB')
            print('lidar panel retry', attempt, r.stderr.decode()[-300:], flush=True)
        raise RuntimeError('lidar panel failed')
    n = 256
    dsm, dem, chm = (surf(k, b, n) for k in ('dsm', 'dem', 'chm'))
    ok = (dsm > -1000) & (dem > -1000); h = np.where(ok, (dsm - dem) * FT, 0); chm = np.where(chm < -1000, 0, chm * FT)
    top = np.where(ok, dsm * FT, np.nanmedian(dem) * FT); cell = (b[2] - b[0]) / n
    dy, dx = np.gradient(top, cell); sh = np.clip(0.62 + 0.38 * ((-dx - dy) / np.sqrt(1 + dx * dx + dy * dy)), 0.15, 1)[..., None]
    rgb = np.empty((n, n, 3)); rgb[:] = [120, 120, 120]
    veg = h >= 1; bld = (h >= 2.0) & (chm < 0.5)
    rgb[veg & (h < 3)] = [150, 200, 120]; rgb[veg & (h >= 3) & (h < 10)] = [70, 150, 70]; rgb[veg & (h >= 10)] = [25, 90, 40]
    t = np.clip((h - 2) / 10, 0, 1)[..., None]
    rgb = rgb * sh
    rgb = np.where(bld[..., None], ((1 - t) * np.array([255, 185, 90]) + t * np.array([190, 80, 20])) * (0.8 + 0.2 * sh), rgb)
    im = Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8))
    return im.resize((PX, PX), Image.BICUBIC)


def ortho(b, px=1024):
    return c_ortho(b, px, U)


def draw(im, b, L, k=1.0):
    im = im.copy(); d = ImageDraw.Draw(im); s = im.width / (b[2] - b[0])
    T = lambda x, y: ((x - b[0]) * s, (b[3] - y) * s)

    def poly(g, col, w):
        for q in getattr(g, 'geoms', [g]):
            if q.geom_type == 'Polygon': d.line([T(*c) for c in q.exterior.coords], fill=col, width=max(1, round(w * k)), joint='curve')
    for g in L['parcel']: poly(g, (255, 255, 255), 2)
    for g in L['outl']: poly(g, (255, 214, 0), 2)
    for g in L['lnew']: poly(g, (255, 0, 200), 3)
    r = 5 * k
    for g in L.get('fema', []):
        x, y = T(g.x, g.y); d.ellipse([x - r, y - r, x + r, y + r], outline=(255, 120, 0), width=round(3 * k))
    for g in L.get('addr', []):
        x, y = T(g.x, g.y); d.rectangle([x - r, y - r, x + r, y + r], fill=(0, 220, 255), outline=(0, 0, 0), width=max(1, round(k)))
    for g in L.get('addrx', []):
        x, y = T(g.x, g.y); d.rectangle([x - r, y - r, x + r, y + r], fill=(255, 40, 40), outline=(0, 0, 0), width=max(1, round(k)))
    return im


def main(workers=6):
    os.makedirs(p('work', 'views'), exist_ok=True); os.makedirs(p('work', 'cviews'), exist_ok=True)
    K = pd.read_csv(p('work', sys.argv[2] if len(sys.argv) > 2 else 'sample.csv'), dtype={'ain': str})
    P = gpd.read_parquet(p('work', 'parcels_t.parquet')).set_index('ain')
    c = gpd.read_parquet(p('work', 'cams_p.parquet')); c = c[c.known | c.fire]; o = gpd.read_parquet(p('work', 'outlines_p.parquet'))
    f = gpd.read_parquet(p('work', 'fema_p.parquet')); f = f[f.res]; ln = gpd.read_parquet(p('work', 'lidar_new.parquet'))
    items = naip_items(list(transform_bounds(U, 4326, *P.loc[K.ain].total_bounds)))

    os.makedirs(p('work', 'vcache'), exist_ok=True)

    def one(k):
        # rendered once per parcel and view square (work/vcache/<ain>_<x0>_<y0>_<width>_*), then linked under the run's key
        b = view_box(P.loc[k.ain].geometry, k.ain); tag = f'{k.ain}_{b[0]:.0f}_{b[1]:.0f}_{b[2] - b[0]:.0f}'
        fv, fc = p('work', 'vcache', tag + '_v.webp'), p('work', 'vcache', tag + '_c.webp')
        for a, q in ((fv, p('work', 'views', k.key + '.webp')), (fc, p('work', 'cviews', k.key + '.webp'))):
            if os.path.lexists(q): os.remove(q)
        json.dump(dict(key=k.key, ain=k.ain, bounds=b, m_per_px=round((b[2] - b[0]) / 1024, 3)), open(p('work', 'views', k.key + '.json'), 'w'))
        try: return render(k, fv, fc)
        finally:
            for a, b in ((fv, p('work', 'views', k.key + '.webp')), (fc, p('work', 'cviews', k.key + '.webp'))):
                if os.path.exists(a): os.symlink(os.path.abspath(a), b)

    def render(k, fv, fc):
        if os.path.exists(fv) and os.path.exists(fc): return None
        g = P.loc[k.ain].geometry; b = view_box(g, k.ain); bx = box(*b)
        L = dict(parcel=[g], outl=list(o.geometry.iloc[o.sindex.query(bx)]), lnew=list(ln.geometry.iloc[ln.sindex.query(bx)]),
                 fema=list(f.geometry.iloc[f.sindex.query(bx)].representative_point()), addr=list(c[c.known].geometry.iloc[c[c.known].sindex.query(bx)]), addrx=list(c[c.fire].geometry.iloc[c[c.fire].sindex.query(bx)]))
        if not os.path.exists(fv):
            a = naip(items, b); W = Image.new('RGB', (PX * 3 + 16, PX), 'white')
            W.paste(a, (0, 0)); W.paste(draw(a, b, L), (PX + 8, 0)); W.paste(draw(lidar(b), b, dict(L, fema=[], addr=[], addrx=[], lnew=[])), (2 * PX + 16, 0))
            W.save(fv, quality=82)
        if not os.path.exists(fc):
            a = ortho(b).filter(ImageFilter.UnsharpMask(radius=1.2, percent=40, threshold=3)); W = Image.new('RGB', (2056, 1024), 'white')
            W.paste(a, (0, 0)); W.paste(draw(a, b, L, 2), (1032, 0)); W.save(fc, quality=76, method=5)
        return k.key
    with cf.ThreadPoolExecutor(workers) as ex:
        for i, r in enumerate(ex.map(one, [k for _, k in K.iterrows()])):
            if i % 25 == 0: print(i, r, flush=True)
    print('done', len(K))


if __name__ == '__main__':
    main(*map(int, sys.argv[1:2]))  # [workers] [sample csv in work/]
