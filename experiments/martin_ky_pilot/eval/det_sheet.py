# Example sheets: ortho (0.15 m, 80 m box) with model detections, lidar roofs, FEMA points, the address point and
# the 30 m match circle, next to one oblique chip. Sheet 1: labeled addresses (homes found / missed, false alarms).
# Sheet 2: existing footprints the model missed. Needs det_pilot.py run first.
# out: W/examples/ortho_model_homes.jpg, W/examples/ortho_model_footprint_misses.jpg
import os, sys, numpy as np, pandas as pd, geopandas as gpd, rasterio, warnings
warnings.filterwarnings('ignore')
from rasterio.windows import from_bounds
from rasterio.enums import Resampling
from shapely.geometry import box, Point
from PIL import Image, ImageDraw, ImageFont
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from rlconfig import load, d, w
C = load(); P = C.proj_crs
FT = C.FT; HWm = 40; HW = HWm * FT; N = 400
OR = gpd.read_file(d(C, 'meta', 'ortho_index.gpkg')).set_crs(C.ortho.index_crs_override, allow_override=True).to_crs(P)
D = gpd.read_file(w(C, 'det', 'pilot_ortho_0.3.gpkg'))
L = gpd.read_file(d(C, 'lidar_roofs.gpkg')).to_crs(P)
F = gpd.read_file(d(C, 'fema.geojson')).to_crs(P); F['geometry'] = F.representative_point()
B = gpd.read_file(w(C, 'bldg_scored2.gpkg')).to_crs(P)
try: font = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf', 15); fb = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', 17)
except Exception: font = fb = ImageFont.load_default()

def ortho(x, y):
    b = (x - HW, y - HW, x + HW, y + HW); img = np.zeros((3, N, N), np.uint8)
    for u in OR[OR.intersects(box(*b))].aws_url:
        with rasterio.open('/vsicurl/' + u) as s:
            a = s.read([1, 2, 3], window=from_bounds(*b, s.transform), out_shape=(3, N, N), boundless=True, fill_value=0, resampling=Resampling.average)
        f = (img.sum(0) == 0) & (a.sum(0) > 0); img[:, f] = a[:, f]
    return Image.fromarray(np.moveaxis(img, 0, -1))

def px(x, y, cx, cy): return ((x - cx + HW) / (2 * HW) * N, (cy + HW - y) / (2 * HW) * N)
def ring(dr, g, cx, cy, col, w, dash=False):
    for geom in getattr(g, 'geoms', [g]):
        pts = [px(a, b, cx, cy) for a, b in geom.exterior.coords]
        if dash:
            for i in range(0, len(pts) - 1, 2): dr.line([pts[i], pts[i + 1]], fill=col, width=w)
        else: dr.line(pts, fill=col, width=w)

def panel(key, x, y, title, sub, color, chipkey=None, fp_geom=None):
    im = ortho(x, y).convert('RGB'); dr = ImageDraw.Draw(im); bb = box(x - HW, y - HW, x + HW, y + HW)
    for g in L[L.intersects(bb)].geometry: ring(dr, g, x, y, (0, 220, 255), 2)
    if fp_geom is not None: ring(dr, fp_geom, x, y, (255, 230, 0), 3)
    d = D[(D.key == key)]
    for r in d.itertuples():
        if r.score >= 0.5: ring(dr, r.geometry, x, y, (60, 255, 60), 3)
        elif r.score >= 0.3: ring(dr, r.geometry, x, y, (255, 150, 0), 2, dash=True)
    for p in F[F.intersects(bb)].geometry:
        a, b = px(p.x, p.y, x, y); dr.ellipse([a - 5, b - 5, a + 5, b + 5], outline=(255, 0, 255), width=2)
    c = N / 2; r30 = 30 / (2 * HWm) * N
    if fp_geom is None:
        dr.ellipse([c - r30, c - r30, c + r30, c + r30], outline=(255, 255, 255), width=1)
        dr.line([c - 7, c, c + 7, c], fill=(255, 40, 40), width=3); dr.line([c, c - 7, c, c + 7], fill=(255, 40, 40), width=3)
    W = N + 260; out = Image.new('RGB', (W, N + 62), (250, 250, 248)); out.paste(im, (0, 62))
    od = ImageDraw.Draw(out); od.rectangle([0, 0, W, 6], fill=color)
    od.text((8, 12), title, font=fb, fill=(20, 20, 20)); od.text((8, 36), sub[:62], font=font, fill=(70, 70, 70))
    if chipkey:
        for v in ['Left', 'Fwd', 'Right', 'Bwd']:
            f = w(C, 'chips', f'{chipkey}_{v}.webp')
            if os.path.exists(f):
                ob = Image.open(f).convert('RGB').resize((250, 250)); out.paste(ob, (N + 5, 62))
                od.text((N + 10, 318), f'Oblique ({v}), 60 m', font=font, fill=(70, 70, 70)); break
    return out

def sheet(panels, cols, path, head):
    w, h = panels[0].size; rows = -(-len(panels) // cols); G = 14
    S = Image.new('RGB', (cols * (w + G) + G, rows * (h + G) + G + 120), (255, 255, 255)); d = ImageDraw.Draw(S)
    d.text((G, 14), head[0], font=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', 26), fill=(10, 10, 10))
    d.text((G, 52), head[1], font=font, fill=(50, 50, 50)); d.text((G, 76), head[2], font=font, fill=(50, 50, 50))
    for i, p in enumerate(panels): S.paste(p, (G + (i % cols) * (w + G), 120 + G + (i // cols) * (h + G)))
    S.save(path, quality=86); print(path, S.size)

s = pd.read_csv(w(C, 'sample.csv')); c = pd.read_csv(w(C, 'cand_all.csv'))
s = s.merge(c.rename(columns={'key': 'ck'}), on=['x', 'y'], how='left')
rv = pd.read_csv(w(C, 'review.csv')).set_index('sid'); lab = pd.read_csv(w(C, 'det', 'labeled.csv'))
GREEN, RED, AMB = (40, 160, 70), (200, 50, 40), (220, 140, 0)
hits, miss, fa = [], [], []
for r in lab.itertuples():
    d = D[(D.key == r.key) & (D.score >= 0.5) & (D.area_m2 >= 20) & (D.d <= 30)]
    ck = s.loc[s.sid == r.key, 'ck'].iloc[0]; note = str(rv.loc[r.key, 'note'])
    if r.call == 'dwelling':
        if len(d): hits.append(panel(r.key, r.x, r.y, f'{r.key}  FOUND  (score {d.score.max():.2f})', note, GREEN, ck))
        else: miss.append(panel(r.key, r.x, r.y, f'{r.key}  MISSED', note, RED, ck))
    elif r.call == 'none' and len(d):
        fa.append(panel(r.key, r.x, r.y, f'{r.key}  FALSE ALARM  (score {d.score.max():.2f})', note, AMB, ck))
EX = w(C, 'examples'); os.makedirs(EX, exist_ok=True)
sheet(miss + fa + hits, 3, f'{EX}/ortho_model_homes.jpg',
      [f'Ortho building model on addresses with no footprint: {len(miss)} misses, {len(fa)} false alarms, {len(hits)} finds',
       'Green = model building (score >= 0.5); orange dashed = weak (0.3-0.5); cyan = lidar roof; magenta = FEMA structure; red cross = address point; white circle = 30 m match radius.',
       'Imagery: KyFromAbove 3-inch leaf-off ortho (shown at 0.15 m; model ran at 0.3 m) and obliques. Model: GeoAI building_footprints_usa (Mask R-CNN).'])

fp = gpd.read_file(w(C, 'det', 'ctrl_fp.gpkg')); fpp = pd.read_csv(w(C, 'det', 'ctrl_fp.csv')).set_index('key')
mp = []
for b in fp.itertuples():
    d = D[(D.key == b.key) & (D.score >= 0.5) & (D.area_m2 >= 20)]
    ok = len(d) and d.intersection(b.geometry).area.max() >= 0.3 * b.geometry.area
    if not ok: mp.append((b.key, b.area, b.geometry))
mp = sorted(mp, key=lambda t: t[1])
pick = mp[::max(1, len(mp) // 9)][:9]
Pn = []
for k, a, g in pick:
    x, y = fpp.loc[k, 'x'], fpp.loc[k, 'y']; src = B.loc[B.id.astype(str) == k[1:], 'src']
    Pn.append(panel(k, x, y, f'Footprint {a:.0f} m²  MISSED', f'{src.iloc[0] if len(src) else ""} footprint (yellow)', RED, None, g))
sheet(Pn, 3, f'{EX}/ortho_model_footprint_misses.jpg',
      [f'Existing footprints the ortho model missed ({len(mp)} of {len(fp)} sampled; 9 shown, smallest to largest)',
       'Yellow = existing footprint; green = model building (score >= 0.5); orange dashed = weak (0.3-0.5); cyan = lidar roof; magenta = FEMA structure.',
       'Imagery: KyFromAbove 3-inch leaf-off ortho (shown at 0.15 m; model ran at 0.3 m).'])
