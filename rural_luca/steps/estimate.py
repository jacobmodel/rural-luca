"""What the unchecked address points really hold, from the random sample's AI calls (step unchecked).
in:  W/aicheck/unchecked_calls_<i>.csv (or unchecked_calls.csv): key,call,extra_homes,units,same_building_dots,best_view,
     note; optional hand corrections W/aicheck/unchecked_overrides.csv (key,call)
out: W/aicheck/unchecked_est.json: shares of each call and units per point, scaled to all N unchecked points, with
     95% intervals (finite-population correction); correction = change in units if they hold what the sample holds
"""
import json, os

from .. import estimate
from ..checks import NeedsCalls, calls
from ..rules import unchecked


def overrides(C):
    import pandas as pd
    f = C.w('aicheck', 'unchecked_overrides.csv')
    return dict(pd.read_csv(f, dtype=str).set_index('key').call) if os.path.exists(f) else {}


def sample_calls(C):
    """Sample calls with hand corrections, numeric columns and the sample's ad_index."""
    import pandas as pd
    c = calls(C, 'unchecked_calls_[0-9]*.csv', 'unchecked_calls.csv')
    if c is None: raise NeedsCalls('unchecked_calls_<i>.csv')
    S = pd.read_csv(C.w('aicheck', 'unchecked_sample.csv'))
    c = c.drop_duplicates('key', keep='last')
    assert set(c.key) == set(S.key), f'calls do not match the sample: {sorted(set(S.key) ^ set(c.key))[:10]}'
    return estimate.clean(c, overrides(C)).merge(S[['key', 'ad_index']], on='key')


def N_unchecked(C):
    import geopandas as gpd
    A = gpd.read_file(C.w('addr_scored2.gpkg'), columns=['d_fp', 'fe_kind'], read_geometry=False)
    return int(unchecked(A.d_fp, A.fe_kind).sum())


def run(C):
    S = sample_calls(C); N = N_unchecked(C)
    out = estimate.unchecked(S, N); out['correction'] = [round(v) for v in estimate.correction(S, N)]
    json.dump(out, open(C.w('aicheck', 'unchecked_est.json'), 'w'), indent=1); print(json.dumps(out))
