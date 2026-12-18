"""Composite image for the AI check: left the county photo (1024 px) with the parcel (white), its buildings
numbered (yellow; magenta = lidar roof with no footprint), FEMA residential (orange rings), residential address points
(cyan) and fire-destroyed address points (red); right NAIP May 2024 (top) and lidar height (bottom), 512 px each, same square.
Labels: LIDAR_LABEL env (default 'Lidar height 2023').
usage: python check_imgs.py cands.json cviews_dir views_dir out_dir"""
import json, sys, os
from PIL import Image, ImageDraw, ImageFont
LL = os.environ.get('LIDAR_LABEL', 'Lidar height 2023')
C = json.load(open(sys.argv[1])); cv, vw, out = sys.argv[2:5]; os.makedirs(out, exist_ok=True)
try: FT = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', 22); FS = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', 16)
except Exception: FT = FS = ImageFont.load_default()
pts = lambda r: [(r[i], r[i + 1]) for i in range(0, len(r), 2)]
n = 0
for k, c in C.items():
    fn = f'{out}/{k}.jpg'
    if os.path.exists(fn) or not os.path.exists(f'{cv}/{k}.webp'): continue
    im = Image.open(f'{cv}/{k}.webp').crop((0, 0, 1024, 1024)).convert('RGB'); d = ImageDraw.Draw(im)
    for x, y in c['fe']: d.ellipse([x - 8, y - 8, x + 8, y + 8], outline=(255, 120, 0), width=3)
    d.line(pts(c['par']) + pts(c['par'])[:1], fill=(255, 255, 255), width=3)
    for b in c['b']: d.line(pts(b['r']), fill=(255, 0, 200) if b['t'] == 'lidar' else (255, 214, 0), width=3)
    for x, y in c['ad']: d.rectangle([x - 7, y - 7, x + 7, y + 7], fill=(0, 220, 255), outline=(0, 0, 0), width=2)
    for x, y in c.get('ax', []): d.rectangle([x - 7, y - 7, x + 7, y + 7], fill=(255, 40, 40), outline=(0, 0, 0), width=2)
    for b in c['b']:
        P = pts(b['r']); cx = sum(p[0] for p in P) / len(P); cy = sum(p[1] for p in P) / len(P); t = str(b['id']); w = d.textlength(t, font=FT)
        d.rectangle([cx - w / 2 - 4, cy - 14, cx + w / 2 + 4, cy + 14], fill=(0, 0, 0)); d.text((cx - w / 2, cy - 13), t, fill=(255, 255, 0), font=FT)
    W = Image.new('RGB', (1536, 1024), 'white'); W.paste(im, (0, 0))
    v = Image.open(f'{vw}/{k}.webp').convert('RGB'); W.paste(v.crop((0, 0, 512, 512)), (1024, 0)); W.paste(v.crop((1040, 0, 1552, 512)), (1024, 512))
    d = ImageDraw.Draw(W)
    for y, t in ((0, 'NAIP May 2024'), (512, LL)):
        w = d.textlength(t, font=FS); d.rectangle([1028, y + 4, 1036 + w, y + 26], fill=(0, 0, 0)); d.text((1032, y + 6), t, fill=(255, 255, 255), font=FS)
    W.save(fn, quality=84); n += 1
print(n)
