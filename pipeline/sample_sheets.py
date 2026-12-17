# Contact sheets for the first hand review (W/sample.csv): NAIP | ortho | four obliques (KENTUCKY-SPECIFIC), read
# straight from the source imagery, with overlays: footprints (yellow), FEMA structures (cyan), lidar roofs
# (orange, if step 9 has run), address points (red), target (magenta ring). 60 m box, 240 px per view.
# usage: sample_sheets.py sample.csv outdir
# out:   <outdir>/<key>.jpg and <outdir>/sheet_NN.jpg (5 rows each, row label = sample id)
import sys, os, json, numpy as np, pandas as pd, geopandas as gpd, rasterio, shapely
from rasterio.windows import from_bounds
from PIL import Image, ImageDraw
from concurrent.futures import ThreadPoolExecutor
from pyproj import Transformer
from shapely.geometry import shape, Point
from rlconfig import load, d, w, naip_items
C = load(); P = C.proj_crs; OB = C.obliques
if OB.enabled: from obl import S3, sensor, deliver, read_win, ground_z
FT = C.FT; HW = 30 * FT; OUT = 240   # 60 m box
samp = pd.read_csv(sys.argv[1]); outdir = sys.argv[2]; os.makedirs(outdir, exist_ok=True)
EO = None
if OB.enabled:
    EO = pd.read_parquet(d(C, 'eo.parquet')); EO['cam'] = EO.ID.str.split('/').str[1].str.split('_').str[0]
kb = pd.read_parquet(d(C, 'buildings.parquet')); KB = gpd.GeoDataFrame(geometry=shapely.from_wkb(kb.geometry), crs=4326).to_crs(P)
FE = gpd.read_file(d(C, 'fema.geojson')).to_crs(P)
AD = gpd.read_file(d(C, 'addr_scored.gpkg')).to_crs(P)
LI = gpd.read_file(d(C, 'lidar_roofs.gpkg')).to_crs(P) if os.path.exists(d(C, 'lidar_roofs.gpkg')) else None
OR = gpd.read_file(d(C, 'meta', 'ortho_index.gpkg')).set_crs(C.ortho.index_crs_override, allow_override=True).to_crs(P)
NA = naip_items(C, C.naip.panel_search_bbox)
NG = [shape(i.geometry) for i in NA]; to_ll = Transformer.from_crs(P, 4326, always_xy=True)
def layers(x, y):
    q = shapely.geometry.box(x - 3 * HW, y - 3 * HW, x + 3 * HW, y + 3 * HW)
    L = [(KB[KB.intersects(q)].geometry, (255, 230, 0)), (FE[FE.intersects(q)].geometry, (0, 230, 255))]
    if LI is not None: L.append((LI[LI.intersects(q)].geometry, (255, 120, 0)))
    return L, AD[AD.intersects(q)].geometry
def draw(im, proj, L, A, x, y):
    dr = ImageDraw.Draw(im)
    for G, col in L:
        for g in G:
            for poly in getattr(g, 'geoms', [g]):
                pts = [proj(X, Y) for X, Y in list(poly.exterior.coords)]
                if all(p is not None for p in pts): dr.line(pts, fill=col, width=1)
    for g in A:
        p = proj(g.x, g.y)
        if p: dr.ellipse((p[0] - 3, p[1] - 3, p[0] + 3, p[1] + 3), fill=(255, 40, 40))
    p = proj(x, y)
    if p: dr.ellipse((p[0] - 14, p[1] - 14, p[0] + 14, p[1] + 14), outline=(255, 0, 255), width=2)
    return im
def nadir_proj(x, y):
    return lambda X, Y: ((X - (x - HW)) / (2 * HW) * OUT, ((y + HW) - Y) / (2 * HW) * OUT)
def ortho(x, y):
    t = OR[OR.contains(Point(x, y))]
    if not len(t): return None
    with rasterio.open('/vsicurl/' + t.iloc[0].aws_url) as s:
        a = s.read([1, 2, 3], window=from_bounds(x - HW, y - HW, x + HW, y + HW, s.transform), out_shape=(3, OUT, OUT), boundless=False)
    return Image.fromarray(np.moveaxis(a, 0, -1))
def naip(x, y):
    lon, lat = to_ll.transform(x, y); p = Point(lon, lat).buffer(0.0006)
    for it, g in zip(NA, NG):
        if g.contains(p):
            with rasterio.open(it.assets['image'].href) as s:
                tr = Transformer.from_crs(P, s.crs, always_xy=True); cx, cy = tr.transform(x, y); h = 30
                a = s.read([1, 2, 3], window=from_bounds(cx - h, cy - h, cx + h, cy + h, s.transform), out_shape=(3, OUT, OUT))
            return Image.fromarray(np.moveaxis(a, 0, -1))
    return None
def oblique(x, y, cam):
    R = OB.frame_search
    E = EO[(EO.cam == cam) & (np.abs(EO.X - x) < R) & (np.abs(EO.Y - y) < R)]
    best = None
    for e in E.itertuples():
        col, row, _ = sensor(e, x, y, OB.z_guess)
        if not (0 < col < e.CamWidthPx and 0 < row < e.CamHeighPx): continue
        dd = np.hypot(col / e.CamWidthPx - .5, row / e.CamHeighPx - .5)
        if best is None or dd < best[0]: best = (dd, e)
    if best is None: return None, None
    e = best[1]; z = ground_z(e.ID, x, y)
    with rasterio.open('/vsicurl/' + S3 + e.ID + '.tif') as s:
        col, row, _ = sensor(e, x, y, z); cd, rd = deliver(e, col, row, s.width, s.height, 0)
        # window sized to ~60 m: ground sample distance from projecting a 30 m offset
        c2, r2, _ = sensor(e, x + HW, y, z); c3, r3, _ = sensor(e, x, y + HW, z)
        h = int(max(np.hypot(c2 - col, r2 - row), np.hypot(c3 - col, r3 - row)) * s.width / e.CamWidthPx)
        a = read_win(s, cd, rd, h, OUT)
        sc = s.width / e.CamWidthPx
    if a is None: return None, None
    def proj(X, Y):
        cc, rr, _ = sensor(e, X, Y, z); return ((cc * sc - cd + h) * OUT / (2 * h), (rr * sc - rd + h) * OUT / (2 * h))
    return Image.fromarray(np.moveaxis(a, 0, -1)), proj
def panel(r):
    f = f'{outdir}/{r.key}.jpg'
    if os.path.exists(f): return f
    x, y = r.x, r.y; L, A = layers(x, y); tiles = []
    for nm, fn in [(f'NAIP {C.naip.year} (60 cm)', naip), ('ortho (3 in)', ortho)]:
        try: im = fn(x, y)
        except Exception: im = None
        tiles.append((nm, draw(im, nadir_proj(x, y), L, A, x, y) if im is not None else None))
    if OB.enabled:
        for cam in ['Fwd', 'Bwd', 'Left', 'Right']:
            try: im, pj = oblique(x, y, cam)
            except Exception as ex: im = None; print('obl err', r.key, cam, ex, flush=True)
            tiles.append((f'Oblique {cam} (3 in)', draw(im, pj, L, A, x, y) if im is not None else None))
    W = Image.new('RGB', (6 * (OUT + 4), OUT + 18), 'white'); dr = ImageDraw.Draw(W)
    for i, (t, im) in enumerate(tiles):
        if im is not None: W.paste(im, (i * (OUT + 4), 18))
        dr.text((i * (OUT + 4) + 2, 3), t, fill=(0, 0, 0))
    W.save(f, quality=85); return f
with ThreadPoolExecutor(4) as ex: done = list(ex.map(panel, samp.itertuples()))
per = 5
for k in range(0, len(samp), per):
    rows = samp.iloc[k:k + per]; ims = [Image.open(f'{outdir}/{r.key}.jpg') for r in rows.itertuples()]
    S = Image.new('RGB', (ims[0].width + 70, sum(i.height + 6 for i in ims)), 'white'); dr = ImageDraw.Draw(S); yy = 0
    for r, im in zip(rows.itertuples(), ims):
        dr.text((4, yy + 40), str(r.sid), fill=(0, 0, 0)); S.paste(im, (70, yy)); yy += im.height + 6
    S.save(f'{outdir}/sheet_{k // per:02d}.jpg', quality=85)
print('panels', len(done))
