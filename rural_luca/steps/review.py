"""AI-check sets for the five queues: keys, batches and six-view panels (rural_luca/panels.py), and the rendered
instructions (prompts/ai_check.md). Only spots with chips are included.
 - a and e: keys_all.csv (every e spot, then every a spot), shuffled (seed 5) into review.batches.ae batches batch_<i>.csv
 - b and l: keys_bl.csv (cand_ab, cand_a2, cand_l order) into batches batch_bl_<i>.csv (every n-th key)
 - p:       keys_p.csv (cand_p order) into batches batch_p_<i>.csv (the label leaves out the FEMA class on purpose)
The checker writes calls_<i>.csv, calls_bl_<i>.csv and calls_p_<i>.csv; step aicheck merges them.
out: W/aicheck/keys_all.csv, keys_bl.csv, keys_p.csv, batch_*.csv, panels/<key>.jpg, PROMPT_ai_check.md
"""
import os

from ..checks import render, write_batches
from ..rules import queue_a

LABEL = {'e': 'FEMA residential structure (ring), no address point within 30 m',
         'a': 'Address point (ring), no building footprint within 30 m',
         'b': 'Building footprint (ring), no address point within 30 m',
         'l': 'Lidar roof (ring) on no footprint map, no address point within 30 m',
         'p': 'Address point (ring) with a building footprint within 30 m'}


def with_chips(C, K):
    ok = K.key.map(lambda k: os.path.exists(C.w('chips', f'{k}.json')))
    print('missing chips', int((~ok).sum())); return K[ok].reset_index(drop=True)


def keyed(keys):
    import pandas as pd
    keys = list(keys); return pd.DataFrame(dict(key=keys, label=[LABEL[k[0]] for k in keys]))


def cand_xy(C, extra=()):
    """key -> (x, y) for every candidate file present."""
    import pandas as pd
    fs = ['cand_ab.csv', 'cand_a2.csv', 'cand_l.csv', 'cand_e.csv', 'cand_p.csv', *extra]
    return pd.concat([pd.read_csv(C.w(f))[['key', 'x', 'y']] for f in fs if os.path.exists(C.w(f))]).drop_duplicates('key').set_index('key')


def draw(C, K, out, extra=()):
    """Six-view panels for the keys in K (key, label) into out, `workers` at a time."""
    from concurrent.futures import ThreadPoolExecutor
    from ..panels import Layers, six_view
    os.makedirs(out, exist_ok=True); xy = cand_xy(C, extra); L = Layers(C)
    todo = [r for r in K.itertuples() if not os.path.exists(os.path.join(out, f'{r.key}.jpg'))]
    with ThreadPoolExecutor(C.workers) as ex:
        list(ex.map(lambda r: six_view(C, r.key, *xy.loc[r.key, ['x', 'y']], getattr(r, 'label', ''), C.w('chips'), L, out), todo))
    print('panels', len(todo), 'new of', len(K))


def run(C):
    import geopandas as gpd, pandas as pd
    os.makedirs(C.w('aicheck'), exist_ok=True); n = C.review.batches
    A = gpd.read_file(C.w('addr_scored2.gpkg'))
    e = list(pd.read_csv(C.w('cand_e.csv')).key); a = ['a%d' % i for i in A.index[queue_a(A.d_fp)]]
    K = with_chips(C, keyed(e + a))
    K.to_csv(C.w('aicheck', 'keys_all.csv'), index=False); write_batches(C, K, n.ae, 'batch', seed=5)
    bl = pd.concat([pd.read_csv(C.w(f)) for f in ('cand_ab.csv', 'cand_a2.csv', 'cand_l.csv')]).key   # the site's row order
    Kbl = with_chips(C, keyed(k for k in bl if k[0] in 'bl'))
    Kbl.to_csv(C.w('aicheck', 'keys_bl.csv'), index=False); write_batches(C, Kbl, n.bl, 'batch_bl')
    Kp = with_chips(C, keyed(pd.read_csv(C.w('cand_p.csv')).key))
    Kp.to_csv(C.w('aicheck', 'keys_p.csv'), index=False); write_batches(C, Kp, n.p, 'batch_p')
    draw(C, pd.concat([K, Kbl, Kp]), C.w('aicheck', 'panels'))
    render(C, 'ai_check', 'ai_check', batches_ae=n.ae, batches_bl=n.bl, batches_p=n.p)
