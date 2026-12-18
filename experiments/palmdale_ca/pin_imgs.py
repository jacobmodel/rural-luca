"""Numbered-building images for the pinpoint check: clean county photo, parcel (white), parcel buildings numbered (yellow), address points (cyan).
usage: python pin_imgs.py $R/work/cands.json $R/site/data/parcels.json $R/work/cviews $R/work/pin"""
import json, sys, os
from PIL import Image, ImageDraw, ImageFont
cands = json.load(open(sys.argv[1])); P = {p['key']: p for p in json.load(open(sys.argv[2]))}; cv, out = sys.argv[3], sys.argv[4]
os.makedirs(out, exist_ok=True)
try: FT = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', 22)
except Exception: FT = ImageFont.load_default()
keys = [k for k, p in P.items() if p.get('luca_action') == 'add' and k in cands]
for k in keys:
    c = cands[k]; im = Image.open(f'{cv}/{k}.webp').crop((0, 0, 1024, 1024)).convert('RGB'); d = ImageDraw.Draw(im)
    pts = lambda r: [(r[i], r[i + 1]) for i in range(0, len(r), 2)]
    d.line(pts(c['par']), fill=(255, 255, 255), width=3)
    for b in c['b']:
        d.line(pts(b['r']), fill=(255, 214, 0), width=3)
    for x, y in c['ad']:
        d.rectangle([x - 7, y - 7, x + 7, y + 7], fill=(0, 220, 255), outline=(0, 0, 0), width=2)
    for b in c['b']:
        P2 = pts(b['r']); cx = sum(p[0] for p in P2) / len(P2); cy = sum(p[1] for p in P2) / len(P2)
        t = str(b['id']); w = d.textlength(t, font=FT)
        d.rectangle([cx - w / 2 - 4, cy - 14, cx + w / 2 + 4, cy + 14], fill=(0, 0, 0)); d.text((cx - w / 2, cy - 13), t, fill=(255, 255, 0), font=FT)
    im.save(f'{out}/{k}.jpg', quality=85)
print(len(keys))
