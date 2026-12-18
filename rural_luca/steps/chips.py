"""Six 60 m views per candidate spot (NAIP, ortho, four obliques; no overlays), each with an affine from ground (proj
units, relative to the spot) to pixel, so the review panels and the site can draw any layer on top. 256 px with the
pilot's nearest-pixel reads; spots run in parallel threads (`workers`). A spot whose json exists is skipped, and any
spot missing a view (network errors) is cut again once.
The ortho view needs step indexes; obliques are skipped if obliques.enabled is false.
out: W/chips/<key>.json, W/chips/<key>_<view>.webp, W/cand_all.csv, W/chips_done.json
"""
import json, os

QUEUES = ['cand_ab.csv', 'cand_a2.csv', 'cand_l.csv']


def cut(C, cand, outdir, views, workers):
    """Cut the views for every row of cand (key, x, y) into outdir, `workers` spots at a time."""
    from concurrent.futures import ThreadPoolExecutor
    os.makedirs(outdir, exist_ok=True); q = 85 if views.out > 256 else 70; n = 0
    with ThreadPoolExecutor(workers) as ex:
        for _ in ex.map(lambda r: views.chip(r.key, r.x, r.y, outdir, q), cand.itertuples()):
            n += 1
            if n % 50 == 0: print('chips', n, len(cand), flush=True)
    print('chips done', n, flush=True)


def views_of(outdir, key):
    """Views of a spot that have both a json entry and an image."""
    f = os.path.join(outdir, f'{key}.json')
    if not os.path.exists(f): return set()
    return {v for v in json.load(open(f))['v'] if os.path.exists(os.path.join(outdir, f'{key}_{v}.webp'))}


def redo(cand, outdir, bad):
    """Drop the json of spots in `bad` so the next cut redoes them; returns their rows."""
    for k in bad: os.remove(os.path.join(outdir, f'{k}.json'))
    return cand[cand.key.isin(bad)]


def spots(C, cand, workers=None, views=None):
    """Cut 256-px chips for any set of spots (used by the later sampling steps too), with one backfill pass."""
    from ..imagery import Views
    views = views or Views(C); workers = workers or C.workers; out = C.w('chips')
    cut(C, cand, out, views, workers)
    bad = [k for k in cand.key if os.path.exists(os.path.join(out, f'{k}.json')) and len(json.load(open(os.path.join(out, f'{k}.json')))['v']) < views.n_views]
    if bad: print('redo', len(bad)); cut(C, redo(cand, out, bad), out, views, workers)


def run(C):
    import pandas as pd
    from ..imagery import Views
    V = Views(C); out = C.w('chips')
    for f in QUEUES: cut(C, pd.read_csv(C.w(f)), out, V, C.workers)
    ca = pd.concat([pd.read_csv(C.w(f)) for f in QUEUES])
    for f in os.listdir(out) if os.path.isdir(out) else []:     # backfill views lost to network errors
        if f.endswith('.json') and len(json.load(open(os.path.join(out, f)))['v']) < V.n_views: os.remove(os.path.join(out, f))
    ca.to_csv(C.w('cand_all.csv'), index=False)
    cut(C, ca, out, V, C.workers); cut(C, pd.read_csv(C.w('cand_e.csv')), out, V, C.workers)
    if os.path.exists(C.w('cand_p.csv')): cut(C, pd.read_csv(C.w('cand_p.csv')), out, V, C.workers)
    n = sum(f.endswith('.json') for f in os.listdir(out))
    json.dump(dict(spots=n), open(C.w('chips_done.json'), 'w'))
