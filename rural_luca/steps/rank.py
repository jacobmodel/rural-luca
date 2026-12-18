"""Review order of the possible adds from the occupancy check (prompts/ai_check.md, last section).
Primary key: the occupancy score (5 lived in, clearly ... 1 not a home). Ties: the first AI check (home before likely
home), then how many sources see a building there (FEMA structure, footprint, lidar roof, model), then FEMA's primary
occupancy (a dwelling class first), then key.
in:  W/aicheck/adds_calls_<i>.csv (or adds_calls.csv): key,score,type,cues,concern; optional hand corrections in
     W/aicheck/adds_overrides.csv (same columns, only the rows changed); site/data/candidates.csv, cand.json
out: W/aicheck/ranked_adds.csv (then the exports are refreshed)
"""
import json

from ..checks import calls

DWELLING = ['Single Family Dwelling', 'Manufactured Home', 'Multi - Family Dwelling']


def sources(i, k):
    """How many sources see a building at a possible add (site info dict i)."""
    t = k[0]
    if t == 'e': return 1 + bool(i.get('fpx')) + bool(i.get('lix')) + (i.get('ms') is not None)
    near = lambda v: v is not None and v <= 3
    return (t == 'b' or near(i.get('dfp'))) + (t == 'l' or near(i.get('dli'))) + near(i.get('dfe'))


def order(A):
    """Sort possible adds (with score, ai_call, src, fema_prim_occ, k) into review order; adds add_rank."""
    A = A.assign(first=(A.ai_call != 'home').astype(int), occ=(~A.fema_prim_occ.fillna('').isin(DWELLING)).astype(int))
    A = A.sort_values(['score', 'first', 'src', 'occ', 'k'], ascending=[False, True, False, True, True]).reset_index(drop=True)
    A['add_rank'] = A.index + 1
    return A


def run(C):
    import os, pandas as pd
    c = calls(C, 'adds_calls_[0-9]*.csv', 'adds_calls.csv')
    c['key'] = c.key.str.strip().str.lower(); c['score'] = c.score.str.strip()
    ov = C.w('aicheck', 'adds_overrides.csv')
    if os.path.exists(ov):
        o = pd.read_csv(ov, dtype=str, keep_default_na=False).set_index('key')
        c = c.set_index('key'); c.update(o); c = c.reset_index(); print('overrides', len(o))
    c['score'] = c.score.astype(int)
    cc = pd.read_csv(C.site_dir('data', 'candidates.csv'), dtype=str)
    A = cc[cc.suggested_action.str.startswith('Possible add')].copy(); A['k'] = A.key.str.lower()
    assert set(A.k) == set(c.key) and len(c) == len(A) == c.key.nunique(), 'calls do not match the possible adds'
    assert c.score.between(1, 5).all()
    I = {r[0]: r[8] for r in json.load(open(C.site_dir('data', 'cand.json')))}
    A['src'] = [sources(I[k], k) for k in A.k]
    A = order(A.merge(c, left_on='k', right_on='key', suffixes=('', '_c')))
    out = A[['k', 'add_rank', 'score', 'type', 'cues', 'concern']].rename(columns={
        'k': 'key', 'score': 'occupancy_score', 'type': 'occupancy_type', 'cues': 'occupancy_cues', 'concern': 'occupancy_concern'})
    out.to_csv(C.w('aicheck', 'ranked_adds.csv'), index=False)
    print(out.occupancy_score.value_counts().sort_index(ascending=False).to_dict())
