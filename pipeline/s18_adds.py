# Step 18. Review order for the possible adds: which ones is someone most likely living in?
# The first AI check worked from 256-px views. This step re-cuts the possible adds at full detail (s11_chips.py hires),
# shows them to a second AI check that scores each 1-5 for "a home someone lives in", and ranks them.
# usage: s18_adds.py keys      -> W/aicheck/adds_keys.csv: the possible adds (from the site's candidates.csv) with x, y
#                                 (run after the exports step; then s11_chips.py hires)
#        s18_adds.py panels    -> W/aicheck/adds_panels/<key>.jpg: 4x2 review panels from W/chips_hr
#        s18_adds.py strips    -> OUT/site/hires/<key>.webp: one 6-view strip per add for the site's zoom box
#        s18_adds.py batches   -> W/aicheck/adds_batch_<i>.csv, 8 batches (every 8th key)
#        s18_adds.py rank      -> W/aicheck/ranked_adds.csv from W/aicheck/adds_calls_<i>.csv (prompts/ai_check.md, occupancy
#                                 section) and optional hand corrections in W/aicheck/adds_overrides.csv (same columns);
#                                 then run the exports step again
import sys, os, glob, json, numpy as np, pandas as pd, geopandas as gpd
from PIL import Image, ImageDraw, ImageFont
from rlconfig import load, w
C = load(); FT = C.FT; S = os.path.join(C.OUT, 'site'); A_DIR = w(C, 'aicheck'); os.makedirs(A_DIR, exist_ok=True)
mode = sys.argv[1]
VO = ['naip', 'ortho', 'Fwd', 'Bwd', 'Left', 'Right']; OUT = 768
KEYS = os.path.join(A_DIR, 'adds_keys.csv')

if mode == 'keys':
    cc = pd.read_csv(os.path.join(S, 'data', 'candidates.csv'), dtype=str)
    ad = cc[cc.suggested_action.str.startswith('Possible add')].key.str.lower()
    X = pd.concat([pd.read_csv(w(C, f))[['key', 'x', 'y']] for f in ['cand_e.csv', 'cand_ab.csv', 'cand_l.csv', 'cand_a2.csv']
                   if os.path.exists(w(C, f))]).drop_duplicates('key')
    k = X[X.key.isin(set(ad))]
    assert len(k) == len(ad), 'a possible add has no coordinates'
    k.to_csv(KEYS, index=False); print('possible adds', len(k))

elif mode == 'panels':
    # 4x2 grid of 448-px tiles: ortho 60 m, ortho 30 m, NAIP 60 m, four obliques 40 m, legend.
    # Magenta ring = the spot; red dots = existing address points within 60 m.
    K = pd.read_csv(KEYS); CH = w(C, 'chips_hr'); OD = os.path.join(A_DIR, 'adds_panels'); os.makedirs(OD, exist_ok=True); T = 448
    AD = gpd.read_file(w(C, 'addr_scored2.gpkg')).to_crs(C.proj_crs); AX = np.c_[AD.geometry.x, AD.geometry.y]
    try:
        F = ImageFont.truetype('DejaVuSans.ttf', 17); FB = ImageFont.truetype('DejaVuSans-Bold.ttf', 20)
    except Exception:
        F = FB = ImageFont.load_default()
    NM = {'Fwd': 'oblique, forward camera', 'Bwd': 'oblique, backward camera', 'Left': 'oblique, left camera', 'Right': 'oblique, right camera'}
    def tile(im, aff, crop, dots, label):
        h = OUT * crop / 2; box = (OUT / 2 - h, OUT / 2 - h, OUT / 2 + h, OUT / 2 + h)
        t = im.crop(tuple(int(round(v)) for v in box)).resize((T, T), Image.LANCZOS); dr = ImageDraw.Draw(t); s = T / (2 * h)
        P = lambda dx, dy: ((aff[0] * dx + aff[1] * dy + aff[2] - box[0]) * s, (aff[3] * dx + aff[4] * dy + aff[5] - box[1]) * s)
        for dx, dy in dots:
            x, y = P(dx, dy)
            if 0 <= x < T and 0 <= y < T: dr.ellipse([x - 6, y - 6, x + 6, y + 6], fill=(255, 40, 40), outline=(255, 255, 255))
        x, y = P(0, 0); r = 26; dr.ellipse([x - r, y - r, x + r, y + r], outline=(255, 79, 216), width=3)
        dr.rectangle([0, T - 26, T, T], fill=(0, 0, 0)); dr.text((6, T - 24), label, fill=(255, 255, 255), font=F)
        return t
    n = 0
    for r in K.itertuples():
        f = os.path.join(CH, f'{r.key}.json')
        if not os.path.exists(f): print('no chips', r.key); continue
        m = json.load(open(f))['v']
        near = np.hypot(AX[:, 0] - r.x, AX[:, 1] - r.y) < 60 * FT; dots = [(a - r.x, b - r.y) for a, b in AX[near]]
        Wm = Image.new('RGB', (4 * T, 2 * T), (30, 26, 24))
        spec = [('ortho', 1, 'ortho, leaf-off, 60 m'), ('ortho', .5, 'ortho, leaf-off, 30 m (zoom)'), ('naip', 1, 'NAIP, summer, 60 m')] + \
               [(c, 2 / 3, NM[c] + ', 40 m') for c in ['Fwd', 'Bwd', 'Left', 'Right']]
        for i, (nm, crop, lab) in enumerate(spec):
            p = os.path.join(CH, f'{r.key}_{nm}.webp')
            if nm in m and os.path.exists(p): Wm.paste(tile(Image.open(p).convert('RGB'), m[nm]['aff'], crop, dots, lab), ((i % 4) * T, (i // 4) * T))
            else: ImageDraw.Draw(Wm).text(((i % 4) * T + 20, (i // 4) * T + 200), 'no image', fill=(200, 200, 200), font=F)
        dr = ImageDraw.Draw(Wm); x0, y0 = 3 * T + 20, T + 20; dr.text((x0, y0), r.key.upper(), fill=(255, 255, 255), font=FB)
        for i, line in enumerate(['Magenta ring: the building in question', '(the point is near its centre).', 'Red dots: existing E911 address points.',
                                  'Views are 60, 30 or 40 m across;', 'obliques look in from the side.']):
            dr.text((x0, y0 + 40 + 26 * i), line, fill=(220, 214, 210), font=F)
        Wm.save(os.path.join(OD, f'{r.key}.jpg'), quality=86); n += 1
    print('panels', n)

elif mode == 'strips':
    # one strip per add, views in the site's order, 768 px each; missing views are left blank
    K = pd.read_csv(KEYS); CH = w(C, 'chips_hr'); OD = os.path.join(S, 'hires'); os.makedirs(OD, exist_ok=True); tot = 0
    for k in K.key:
        Wm = Image.new('RGB', (OUT * 6, OUT), (42, 38, 35))
        for j, v in enumerate(VO):
            p = os.path.join(CH, f'{k}_{v}.webp')
            if os.path.exists(p): Wm.paste(Image.open(p).convert('RGB'), (OUT * j, 0))
        Wm.save(os.path.join(OD, f'{k}.webp'), quality=70, method=6); tot += os.path.getsize(os.path.join(OD, f'{k}.webp'))
    print('strips', len(K), round(tot / 1e6, 1), 'MB')

elif mode == 'batches':
    K = pd.read_csv(KEYS)[['key']]
    for i in range(8): K.iloc[i::8].to_csv(os.path.join(A_DIR, f'adds_batch_{i}.csv'), index=False)
    print('batches', [len(K.iloc[i::8]) for i in range(8)])

elif mode == 'rank':
    # Primary: the occupancy score (5 lived in, clearly ... 1 not a home). Ties: the first AI check (home before likely home),
    # then how many sources see a building there (FEMA structure, footprint, lidar roof, model), then FEMA's primary
    # occupancy (a dwelling class first), then key.
    fs = sorted(glob.glob(os.path.join(A_DIR, 'adds_calls_[0-9]*.csv'))) or [os.path.join(A_DIR, 'adds_calls.csv')]
    calls = pd.concat([pd.read_csv(f, dtype=str, keep_default_na=False) for f in fs])
    calls['key'] = calls.key.str.strip().str.lower(); calls['score'] = calls.score.str.strip()
    # Hand corrections applied after the check, e.g. a structure seen only in the 2024 photo was placed after the 2023
    # flights: score 3, type 'new since 2023' (the prompt now says this, but earlier calls may not follow it).
    ov = os.path.join(A_DIR, 'adds_overrides.csv')
    if os.path.exists(ov):
        o = pd.read_csv(ov, dtype=str, keep_default_na=False).set_index('key')
        calls = calls.set_index('key'); calls.update(o); calls = calls.reset_index(); print('overrides', len(o))
    calls['score'] = calls.score.astype(int)
    cc = pd.read_csv(os.path.join(S, 'data', 'candidates.csv'), dtype=str)
    A = cc[cc.suggested_action.str.startswith('Possible add')].copy(); A['k'] = A.key.str.lower()
    assert set(A.k) == set(calls.key) and len(calls) == len(A) == calls.key.nunique(), 'calls do not match the possible adds'
    assert calls.score.between(1, 5).all()
    I = {r[0]: r[8] for r in json.load(open(os.path.join(S, 'data', 'cand.json')))}
    def sources(k):
        i = I[k]; t = k[0]
        if t == 'e': return 1 + bool(i.get('fpx')) + bool(i.get('lix')) + (i.get('ms') is not None)
        near = lambda v: v is not None and v <= 3
        return (t == 'b' or near(i.get('dfp'))) + (t == 'l' or near(i.get('dli'))) + near(i.get('dfe'))
    A['src'] = A.k.map(sources)
    A = A.merge(calls, left_on='k', right_on='key', suffixes=('', '_c'))
    A['first'] = (A.ai_call != 'home').astype(int)
    A['occ'] = (~A.fema_prim_occ.fillna('').isin(['Single Family Dwelling', 'Manufactured Home', 'Multi - Family Dwelling'])).astype(int)
    A = A.sort_values(['score', 'first', 'src', 'occ', 'k'], ascending=[False, True, False, True, True]).reset_index(drop=True)
    A['add_rank'] = A.index + 1
    out = A[['k', 'add_rank', 'score', 'type', 'cues', 'concern']].rename(columns={
        'k': 'key', 'score': 'occupancy_score', 'type': 'occupancy_type', 'cues': 'occupancy_cues', 'concern': 'occupancy_concern'})
    out.to_csv(os.path.join(A_DIR, 'ranked_adds.csv'), index=False)
    print(out.occupancy_score.value_counts().sort_index(ascending=False).to_dict())
else:
    sys.exit('mode: keys | panels | strips | batches | rank')
