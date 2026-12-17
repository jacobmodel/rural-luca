# Six-view review panels from existing chips (60 m, 256 px), with overlays projected through each chip's affine:
# footprints yellow, FEMA polygons cyan, lidar roofs orange, model buildings green, address points red,
# the spot under review as a magenta ring. These are what the AI checker (prompts/ai_check.md) looks at.
# usage: review_panels.py keys.csv(key[,label]) outdir
import sys, os, json, numpy as np, pandas as pd, geopandas as gpd, shapely
from PIL import Image, ImageDraw, ImageFont
from rlconfig import load, d, w
C = load(); P = C.proj_crs
FT = C.FT; HW = 30 * FT
keys = pd.read_csv(sys.argv[1]); out = sys.argv[2]; os.makedirs(out, exist_ok=True)
cand = pd.concat([pd.read_csv(w(C, f))[['key', 'x', 'y']] for f in ['cand_ab.csv', 'cand_a2.csv', 'cand_l.csv', 'cand_e.csv', 'cand_p.csv'] if os.path.exists(w(C, f))]).drop_duplicates('key').set_index('key')
kb = pd.read_parquet(d(C, 'buildings.parquet')); KB = gpd.GeoDataFrame(geometry=shapely.from_wkb(kb.geometry), crs=4326).to_crs(P)
FE = gpd.read_file(d(C, 'fema.geojson')).to_crs(P)
LI = gpd.read_file(d(C, 'lidar_roofs.gpkg')).to_crs(P)
MO = gpd.read_file(w(C, 'det', 'model_bldg.gpkg')).to_crs(P)
AD = gpd.read_file(w(C, 'addr_scored2.gpkg')).to_crs(P)
VO = ['naip', 'ortho', 'Fwd', 'Bwd', 'Left', 'Right']; VN = {'naip': f'NAIP {C.naip.year} (summer)', 'ortho': 'ortho (leaf-off)', 'Fwd': 'oblique fwd', 'Bwd': 'oblique bwd', 'Left': 'oblique left', 'Right': 'oblique right'}
try: font = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf', 14)
except Exception: font = ImageFont.load_default()
for r in keys.itertuples():
    k = r.key; m = json.load(open(w(C, 'chips', f'{k}.json'))); x, y = cand.loc[k, 'x'], cand.loc[k, 'y']
    q = shapely.geometry.box(x - 3 * HW, y - 3 * HW, x + 3 * HW, y + 3 * HW)
    lay = [(KB[KB.intersects(q)].geometry, (255, 230, 0), 1), (FE[FE.intersects(q)].geometry, (0, 230, 255), 1),
           (LI[LI.intersects(q)].geometry, (255, 130, 0), 2), (MO[MO.intersects(q)].geometry, (60, 255, 90), 2)]
    A = AD[AD.intersects(q)].geometry
    Pn = Image.new('RGB', (6 * 258, 256 + 46), (20, 18, 16)); D = ImageDraw.Draw(Pn)
    D.text((6, 4), f'{k.upper()}   {getattr(r, "label", "")}', font=font, fill=(240, 240, 240))
    for j, v in enumerate(VO):
        if v not in m['v']:
            D.text((j * 258 + 70, 150), 'no image', font=font, fill=(150, 150, 150)); continue
        a = m['v'][v]['aff']
        pr = lambda X, Y: (a[0] * (X - x) + a[1] * (Y - y) + a[2], a[3] * (X - x) + a[4] * (Y - y) + a[5])
        im = Image.open(w(C, 'chips', f'{k}_{v}.webp')).convert('RGB'); dr = ImageDraw.Draw(im)
        for G, col, wd in lay:
            for g in G:
                for poly in getattr(g, 'geoms', [g]):
                    dr.line([pr(X, Y) for X, Y in poly.exterior.coords], fill=col, width=wd)
        for g in A:
            px, py = pr(g.x, g.y); dr.ellipse((px - 3, py - 3, px + 3, py + 3), fill=(255, 40, 40))
        cx, cy = pr(x, y); dr.ellipse((cx - 14, cy - 14, cx + 14, cy + 14), outline=(255, 0, 255), width=2)
        Pn.paste(im, (j * 258, 22)); D.text((j * 258 + 4, 280), VN[v], font=font, fill=(180, 180, 180))
    Pn.save(f'{out}/{k}.jpg', quality=88)
print('panels', len(keys))
