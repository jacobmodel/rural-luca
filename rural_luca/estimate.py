"""Estimates from a random sample of AI-checked address points (the points counted as homes without a check).

Sample calls carry: call (home, likely home, unclear, non-home, no building), units (housing units in the home),
extra_homes (dwellings within 30 m with no point of their own) and same_building_dots (other points on the same
building). Means come with a 95% interval that uses the finite-population correction for a sample of n from N.
"""
import numpy as np
import pandas as pd

from .rules import HOME


def fpc_mean(v, N):
    """(mean, low, high): the sample mean of v and its 95% interval, for a simple random sample of len(v) from N."""
    v = np.asarray(v, float); n = len(v); m = v.mean()
    se = v.std(ddof=1) / np.sqrt(n) * np.sqrt(1 - n / N)
    return m, m - 1.96 * se, m + 1.96 * se


def clean(calls, overrides=None):
    """Numeric columns, and hand corrections ({key: call}) applied."""
    C = calls.copy()
    for k, v in (overrides or {}).items(): C.loc[C.key == k, 'call'] = v
    for c in ('extra_homes', 'same_building_dots'): C[c] = pd.to_numeric(C[c], errors='coerce').fillna(0)
    C['units'] = pd.to_numeric(C.units, errors='coerce')
    return C


def share(C):
    """A point that shares a single-unit home with other points stands for a share of that home."""
    home = C.call.isin(HOME)
    return np.where(home & (C.same_building_dots > 0) & (C.units.fillna(1) <= 1), 1 / (1 + C.same_building_dots), 1.0)


def point_units(C, unclear_as=0, single_unit=False):
    """Housing units each sampled point stands for: its home's units (1 per home if single_unit) times its share,
    plus the homes beside it with no point, plus `unclear_as` for an unclear call."""
    home = C.call.isin(HOME); unc = C.call == 'unclear'
    u = np.where(home, 1 if single_unit else C.units.fillna(1), 0)
    return u * share(C) + C.extra_homes.values + np.where(unc, unclear_as, 0)


def unchecked(C, N):
    """Summary of the sample: shares of each kind of call scaled to the N unchecked points, and units per point
    with unclear counted as 0 and as 1. Values are [mean, low, high]."""
    home = C.call.isin(HOME); nohome = C.call.isin(['no building', 'non-home']); unc = C.call == 'unclear'
    r = lambda t: [round(float(x), 6) for x in t]
    out = dict(N=int(N), n=int(len(C)), calls={k: int(v) for k, v in C.call.value_counts().items()},
               share={k: r(fpc_mean(v.astype(float), N)) for k, v in (('home', home), ('unclear', unc), ('nohome', nohome))},
               units_per_point={str(u): r(fpc_mean(point_units(C, u), N)) for u in (0, 1)},
               extra_homes_per_point=round(float(C.extra_homes.mean()), 3), multi_unit_homes=int((C.units > 1).sum()),
               points_sharing_a_house=int((share(C) < 1).sum()))
    return out


def correction(C, N):
    """Change in housing units if the N unchecked points hold what the sample holds, single-unit, unclear counted as
    a home: [estimate, low, high] of N * mean(units per point) - N."""
    m, lo, hi = fpc_mean(point_units(C, 1, single_unit=True), N)
    return [N * m - N, N * lo - N, N * hi - N]
