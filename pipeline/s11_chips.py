# Step 11. Raw imagery chips for candidate spots (no overlays) + per-chip affine ground(proj units, relative to
# the spot) -> pixel, so the site and the review panels can draw any layer on top.
# Views: naip, ortho, Fwd, Bwd, Left, Right. 60 m box, 256 px. Obliques are KENTUCKY-SPECIFIC (skipped if
# obliques.enabled is false); the ortho view needs an ortho tile index (step 5).
# usage: s11_chips.py all            (cand_ab, cand_a2, cand_l, then backfill, then cand_e, then cand_p)
#        s11_chips.py <cand.csv> [threads]
#        s11_chips.py hires [keys.csv] [threads]: the same views at 768 px (close to the photos' native detail: 60 m is
#            about 790 ortho and 880 oblique pixels) with anti-aliased (average) resampling, for the possible adds
#            (default keys: W/aicheck/adds_keys.csv from s18_adds.py keys). The 256-px views keep the pilot's nearest-pixel
#            reads so they rebuild byte for byte.
# out:   W/chips/<key>.json and W/chips/<key>_<view>.webp; W/cand_all.csv (hires: W/chips_hr/)
import sys, os, json, glob, numpy as np, pandas as pd, geopandas as gpd, rasterio, warnings
warnings.filterwarnings('ignore')
from rasterio.windows import from_bounds
from PIL import Image
from concurrent.futures import ThreadPoolExecutor
from pyproj import Transformer
from shapely.geometry import shape, Point
from rasterio.enums import Resampling
from rlconfig import load, d, w, naip_items
C = load(); P = C.proj_crs; OB = C.obliques
if OB.enabled: from obl import S3, sensor, deliver, read_win, ground_z
HR = len(sys.argv) > 1 and sys.argv[1] == 'hires'
FT = C.FT; HW = 30 * FT; OUT = 768 if HR else 256; QL = 85 if HR else 70
RS = Resampling.average if HR else None; RSK = {'resampling': RS} if HR else {}
outdir = w(C, 'chips_hr' if HR else 'chips'); os.makedirs(outdir, exist_ok=True)
EO = None
if OB.enabled:
    EO = pd.read_parquet(d(C, 'eo.parquet')); EO['cam'] = EO.ID.str.split('/').str[1].str.split('_').str[0]
OR = gpd.read_file(d(C, 'meta', 'ortho_index.gpkg')).set_crs(C.ortho.index_crs_override, allow_override=True).to_crs(P) if os.path.exists(d(C, 'meta', 'ortho_index.gpkg')) else None
NA = naip_items(C)
NG = [shape(i.geometry) for i in NA]; to_ll = Transformer.from_crs(P, 4326, always_xy=True)
NADIR = [OUT / (2 * HW), 0, OUT / 2, 0, -OUT / (2 * HW), OUT / 2]
def ortho(x, y):
    if OR is None: return None
    t = OR[OR.contains(Point(x, y))]
    if not len(t): return None
    with rasterio.open('/vsicurl/' + t.iloc[0].aws_url) as s:
        a = s.read([1, 2, 3], window=from_bounds(x - HW, y - HW, x + HW, y + HW, s.transform), out_shape=(3, OUT, OUT), boundless=False, **RSK)
    return a
def naip(x, y):
    lon, lat = to_ll.transform(x, y); p = Point(lon, lat).buffer(0.0006)
    for it, g in zip(NA, NG):
        if g.contains(p):
            with rasterio.open(it.assets['image'].href) as s:
                tr = Transformer.from_crs(P, s.crs, always_xy=True); cx, cy = tr.transform(x, y); h = 30
                return s.read([1, 2, 3], window=from_bounds(cx - h, cy - h, cx + h, cy + h, s.transform), out_shape=(3, OUT, OUT), **RSK)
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
    if best is None: return None, None, None
    e = best[1]; z = ground_z(e.ID, x, y)
    with rasterio.open('/vsicurl/' + S3 + e.ID + '.tif') as s:
        col, row, _ = sensor(e, x, y, z); cd, rd = deliver(e, col, row, s.width, s.height, 0)
        c2, r2, _ = sensor(e, x + HW, y, z); c3, r3, _ = sensor(e, x, y + HW, z)
        h = int(max(np.hypot(c2 - col, r2 - row), np.hypot(c3 - col, r3 - row)) * s.width / e.CamWidthPx)
        a = read_win(s, cd, rd, h, OUT, RS); sc = s.width / e.CamWidthPx
    if a is None: return None, None, None
    g = np.linspace(-1.5 * HW, 1.5 * HW, 5); Pp = []; Q = []
    for dx in g:
        for dy in g:
            cc, rr, _ = sensor(e, x + dx, y + dy, z)
            Pp.append([dx, dy, 1]); Q.append([(cc * sc - cd + h) * OUT / (2 * h), (rr * sc - rd + h) * OUT / (2 * h)])
    A, res, *_ = np.linalg.lstsq(np.array(Pp), np.array(Q), rcond=None)
    err = float(np.abs(np.array(Pp) @ A - np.array(Q)).max())
    aff = [A[0, 0], A[1, 0], A[2, 0], A[0, 1], A[1, 1], A[2, 1]]
    return a, [round(float(v), 5) for v in aff], {'frame': e.ID, 'z': round(float(z), 1), 'err': round(err, 2)}
def chip(r):
    f = f'{outdir}/{r.key}.json'
    if os.path.exists(f): return
    x, y = r.x, r.y; meta = {'key': r.key, 'v': {}}
    for nm, fn in [('naip', naip), ('ortho', ortho)]:
        try: a = fn(x, y)
        except Exception as ex: a = None
        if a is not None and a.max() > 0:
            Image.fromarray(np.moveaxis(a, 0, -1)).save(f'{outdir}/{r.key}_{nm}.webp', quality=QL); meta['v'][nm] = {'aff': NADIR}
    if OB.enabled:
        for cam in ['Fwd', 'Bwd', 'Left', 'Right']:
            try: a, aff, info = oblique(x, y, cam)
            except Exception as ex: a = None; print('err', r.key, cam, ex, flush=True)
            if a is not None:
                Image.fromarray(np.moveaxis(a, 0, -1)).save(f'{outdir}/{r.key}_{cam}.webp', quality=QL); meta['v'][cam] = dict(aff=aff, **info)
    json.dump(meta, open(f, 'w'))
def run(cand, threads):
    n = 0
    with ThreadPoolExecutor(threads) as ex:
        for _ in ex.map(chip, cand.itertuples()):
            n += 1
            if n % 50 == 0: print('chips', n, flush=True)
    print('CHIPSDONE', n, flush=True)
if __name__ == '__main__':
    if sys.argv[1] == 'all':
        for f, t in [('cand_ab.csv', 6), ('cand_a2.csv', 4), ('cand_l.csv', 6)]: run(pd.read_csv(w(C, f)), t)
        # backfill views lost to network errors: redo any candidate missing a view
        nv = 1 + (OR is not None) + (4 if OB.enabled else 0)   # 6 in Kentucky
        for f in glob.glob(f'{outdir}/*.json'):
            if len(json.load(open(f))['v']) < nv: os.remove(f)
        ca = pd.concat([pd.read_csv(w(C, f)) for f in ['cand_ab.csv', 'cand_a2.csv', 'cand_l.csv']]); ca.to_csv(w(C, 'cand_all.csv'), index=False)
        run(ca, 6); run(pd.read_csv(w(C, 'cand_e.csv')), 6)
        if os.path.exists(w(C, 'cand_p.csv')): run(pd.read_csv(w(C, 'cand_p.csv')), 8)
    elif HR:
        K = pd.read_csv(sys.argv[2] if len(sys.argv) > 2 else w(C, 'aicheck', 'adds_keys.csv')); th = int(sys.argv[3]) if len(sys.argv) > 3 else 8
        run(K, th)
        # backfill: each spot should have the same views as its 256-px chip (same frames); redo any that lost one
        def views(dr, k):
            f = os.path.join(dr, f'{k}.json')
            return {v for v in json.load(open(f))['v'] if os.path.exists(os.path.join(dr, f'{k}_{v}.webp'))} if os.path.exists(f) else set()
        bad = [k for k in K.key if views(outdir, k) != views(w(C, 'chips'), k)]
        for k in bad: os.remove(os.path.join(outdir, f'{k}.json'))
        if bad: print('redo', len(bad)); run(K[K.key.isin(bad)], 4)
    else:
        run(pd.read_csv(sys.argv[1]), int(sys.argv[2]) if len(sys.argv) > 2 else 6)
