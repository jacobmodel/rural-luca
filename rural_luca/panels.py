"""Review panels drawn from the chips: what the AI checker looks at.

- six_view(): one row of six 60 m views (256 px) with every layer drawn through each view's affine:
  footprints yellow, FEMA cyan, lidar roofs orange, model buildings green, address points red, the spot a
  magenta ring.
- hires(): a 4x2 grid from the 768-px views (ortho 60 m and 30 m, NAIP, four obliques at 40 m) with address
  points and the ring, for the occupancy check and the LUCA tagger.
- strip(): the six 768-px views side by side, for the site's zoom box.
- location(): two ortho views for the LUCA tagger's location pass: 150 m around a dwelling and 50 m around the
  nearest address point (the six-view panels are 60 m across, so a point 30-60 m away is often out of frame).
- contact_sheet(): a grid of tiles (the sweep's model buildings).
"""
import json, os

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from .imagery import VIEWS

FILL = (255, 40, 40); RING = (255, 0, 255)


def font(size=14, bold=False):
    for f in (f'DejaVuSans{"-Bold" if bold else ""}.ttf', f'/usr/share/fonts/truetype/dejavu/DejaVuSans{"-Bold" if bold else ""}.ttf'):
        try: return ImageFont.truetype(f, size)
        except Exception: pass
    return ImageFont.load_default()


class Layers:
    """Every overlay layer in proj_crs, with spatial indexes for fast window queries."""

    def __init__(self, C):
        import geopandas as gpd, pandas as pd
        from .geo import gdf_wkb
        P = C.proj_crs
        kb = pd.read_parquet(C.d('buildings.parquet'), columns=['geometry'])
        self.lines = [(gdf_wkb(kb).to_crs(P), (255, 230, 0), 1),
                      (gpd.read_parquet(C.d('fema.parquet')).to_crs(P), (0, 230, 255), 1),
                      (gpd.read_file(C.d('lidar_roofs.gpkg')).to_crs(P), (255, 130, 0), 2),
                      (gpd.read_file(C.w('det', 'model_bldg.gpkg')).to_crs(P), (60, 255, 90), 2)]
        self.points = gpd.read_file(C.w('addr_scored2.gpkg')).to_crs(P)

    @staticmethod
    def _near(G, q):
        """Rows of G touching box q, in file order (the order the pilot drew them)."""
        return G.geometry.values[np.sort(G.sindex.query(q, predicate='intersects'))]

    def around(self, x, y, half):
        import shapely
        q = shapely.geometry.box(x - half, y - half, x + half, y + half)
        return [(self._near(G, q), col, wd) for G, col, wd in self.lines], self._near(self.points, q)


def six_view(C, key, x, y, label, chips, layers, out):
    """Write <out>/<key>.jpg: the six views with overlays, a title line and view names."""
    HW = 30 * C.FT; F = font(14)
    names = {'naip': f'NAIP {C.naip.year} (summer)', 'ortho': 'ortho (leaf-off)', 'Fwd': 'oblique fwd', 'Bwd': 'oblique bwd',
             'Left': 'oblique left', 'Right': 'oblique right'}
    m = json.load(open(os.path.join(chips, f'{key}.json')))
    lay, A = layers.around(x, y, 3 * HW)
    Pn = Image.new('RGB', (6 * 258, 256 + 46), (20, 18, 16)); D = ImageDraw.Draw(Pn)
    D.text((6, 4), f'{key.upper()}   {label}', font=F, fill=(240, 240, 240))
    for j, v in enumerate(VIEWS):
        if v not in m['v']:
            D.text((j * 258 + 70, 150), 'no image', font=F, fill=(150, 150, 150)); continue
        a = m['v'][v]['aff']
        pr = lambda X, Y: (a[0] * (X - x) + a[1] * (Y - y) + a[2], a[3] * (X - x) + a[4] * (Y - y) + a[5])
        im = Image.open(os.path.join(chips, f'{key}_{v}.webp')).convert('RGB'); dr = ImageDraw.Draw(im)
        for G, col, wd in lay:
            for g in G:
                for poly in getattr(g, 'geoms', [g]):
                    dr.line([pr(X, Y) for X, Y in poly.exterior.coords], fill=col, width=wd)
        for g in A:
            px, py = pr(g.x, g.y); dr.ellipse((px - 3, py - 3, px + 3, py + 3), fill=FILL)
        cx, cy = pr(x, y); dr.ellipse((cx - 14, cy - 14, cx + 14, cy + 14), outline=RING, width=2)
        Pn.paste(im, (j * 258, 22)); D.text((j * 258 + 4, 280), names[v], font=F, fill=(180, 180, 180))
    Pn.save(os.path.join(out, f'{key}.jpg'), quality=88)


HIRES_NAMES = {'Fwd': 'oblique, forward camera', 'Bwd': 'oblique, backward camera', 'Left': 'oblique, left camera', 'Right': 'oblique, right camera'}


def hires(key, x, y, chips, points_xy, ft, out, T=448, OUT=768):
    """Write <out>/<key>.jpg: a 4x2 grid of 448-px tiles from the 768-px views: ortho 60 m, ortho 30 m, NAIP 60 m,
    four obliques at 40 m, and a legend. Magenta ring = the spot; red dots = address points within 60 m.
    False if the spot has no chips."""
    f = os.path.join(chips, f'{key}.json')
    if not os.path.exists(f): return False
    F, FB = font(17), font(20, bold=True)

    def tile(im, aff, crop, dots, label):
        h = OUT * crop / 2; box = (OUT / 2 - h, OUT / 2 - h, OUT / 2 + h, OUT / 2 + h)
        t = im.crop(tuple(int(round(v)) for v in box)).resize((T, T), Image.LANCZOS); dr = ImageDraw.Draw(t); s = T / (2 * h)
        P = lambda dx, dy: ((aff[0] * dx + aff[1] * dy + aff[2] - box[0]) * s, (aff[3] * dx + aff[4] * dy + aff[5] - box[1]) * s)
        for dx, dy in dots:
            px, py = P(dx, dy)
            if 0 <= px < T and 0 <= py < T: dr.ellipse([px - 6, py - 6, px + 6, py + 6], fill=FILL, outline=(255, 255, 255))
        px, py = P(0, 0); r = 26; dr.ellipse([px - r, py - r, px + r, py + r], outline=(255, 79, 216), width=3)
        dr.rectangle([0, T - 26, T, T], fill=(0, 0, 0)); dr.text((6, T - 24), label, fill=(255, 255, 255), font=F)
        return t

    m = json.load(open(f))['v']
    near = np.hypot(points_xy[:, 0] - x, points_xy[:, 1] - y) < 60 * ft
    dots = [(a - x, b - y) for a, b in points_xy[near]]
    Wm = Image.new('RGB', (4 * T, 2 * T), (30, 26, 24))
    spec = [('ortho', 1, 'ortho, leaf-off, 60 m'), ('ortho', .5, 'ortho, leaf-off, 30 m (zoom)'), ('naip', 1, 'NAIP, summer, 60 m')] + \
           [(c, 2 / 3, HIRES_NAMES[c] + ', 40 m') for c in ['Fwd', 'Bwd', 'Left', 'Right']]
    for i, (nm, crop, lab) in enumerate(spec):
        p = os.path.join(chips, f'{key}_{nm}.webp')
        if nm in m and os.path.exists(p): Wm.paste(tile(Image.open(p).convert('RGB'), m[nm]['aff'], crop, dots, lab), ((i % 4) * T, (i // 4) * T))
        else: ImageDraw.Draw(Wm).text(((i % 4) * T + 20, (i // 4) * T + 200), 'no image', fill=(200, 200, 200), font=F)
    dr = ImageDraw.Draw(Wm); x0, y0 = 3 * T + 20, T + 20; dr.text((x0, y0), key.upper(), fill=(255, 255, 255), font=FB)
    for i, line in enumerate(['Magenta ring: the building in question', '(the point is near its centre).', 'Red dots: existing E911 address points.',
                              'Views are 60, 30 or 40 m across;', 'obliques look in from the side.']):
        dr.text((x0, y0 + 40 + 26 * i), line, fill=(220, 214, 210), font=F)
    Wm.save(os.path.join(out, f'{key}.jpg'), quality=86)
    return True


def strip(key, chips, out, OUT=768):
    """Write <out>/<key>.webp: the six views side by side (missing views blank). Returns its size in bytes."""
    Wm = Image.new('RGB', (OUT * 6, OUT), (42, 38, 35))
    for j, v in enumerate(VIEWS):
        p = os.path.join(chips, f'{key}_{v}.webp')
        if os.path.exists(p): Wm.paste(Image.open(p).convert('RGB'), (OUT * j, 0))
    f = os.path.join(out, f'{key}.webp'); Wm.save(f, quality=70, method=6)
    return os.path.getsize(f)


def contact_sheet(images, path, cols=4):
    """Paste equal-size images into a grid of `cols` columns and save as JPEG."""
    px = images[0].width; rows = (len(images) + cols - 1) // cols
    sh = Image.new('RGB', (cols * px, rows * px))
    for k, im in enumerate(images): sh.paste(im, ((k % cols) * px, (k // cols) * px))
    sh.save(path, quality=88)


def location(key, x, y, OR, points, footprints, ft, out, PX=768):
    """Write <out>/<key>.jpg for the location pass. points, footprints: GeoDataFrames in proj units."""
    from shapely.geometry import Point, box
    from .imagery import ortho_mosaic
    p = Point(x, y); j = points.distance(p).idxmin(); q = points.geometry[j]; dist = p.distance(q) / ft

    def view(cx, cy, m):
        S = m * ft / 2; b = (cx - S, cy - S, cx + S, cy + S); im = ortho_mosaic(OR, b, PX); d = ImageDraw.Draw(im)
        tr = lambda X, Y: ((X - b[0]) / (2 * S) * PX, (b[3] - Y) / (2 * S) * PX)
        for g in footprints.geometry.values[np.sort(footprints.sindex.query(box(*b), predicate='intersects'))]:
            for poly in getattr(g, 'geoms', [g]): d.line([tr(*xy) for xy in poly.exterior.coords], fill=(255, 230, 0), width=1)
        X, Y = tr(x, y); r = 22 if m > 100 else 60; d.ellipse([X - r, Y - r, X + r, Y + r], outline=(255, 79, 216), width=4)
        for g in points.geometry.values[np.sort(points.sindex.query(box(*b), predicate='intersects'))]:
            X, Y = tr(g.x, g.y); big = g.distance(q) < 1; R = 9 if big else 6
            d.ellipse([X - R, Y - R, X + R, Y + R], fill=(255, 30, 30), outline=(255, 255, 255) if big else (0, 0, 0), width=3 if big else 1)
        return im
    sh = Image.new('RGB', (2 * PX, PX + 60), (24, 20, 18)); sh.paste(view(x, y, 150), (0, 60)); sh.paste(view(q.x, q.y, 50), (PX, 60))
    d = ImageDraw.Draw(sh)
    d.text((8, 8), f'{key.upper()}   magenta ring: the dwelling   red dots: E911 address points   white-edged red dot: the nearest one, '
                   f'{dist:.0f} m away   yellow: footprints', fill=(255, 255, 255))
    d.text((8, 32), 'left: 150 m across, centred on the dwelling', fill=(220, 210, 200))
    d.text((PX + 8, 32), 'right: 50 m across, centred on the nearest address point', fill=(220, 210, 200))
    sh.save(os.path.join(out, f'{key}.jpg'), quality=85)
