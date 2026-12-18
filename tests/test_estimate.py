import numpy as np
import pandas as pd
import pytest

from rural_luca import estimate


def test_fpc_mean_by_hand():
    v = [1, 0, 1, 1, 0]; N = 20
    m, lo, hi = estimate.fpc_mean(v, N)
    se = np.std(v, ddof=1) / np.sqrt(5) * np.sqrt(1 - 5 / 20)
    assert m == pytest.approx(0.6) and lo == pytest.approx(0.6 - 1.96 * se) and hi == pytest.approx(0.6 + 1.96 * se)


def test_fpc_census_has_no_error():
    m, lo, hi = estimate.fpc_mean([1, 0, 1, 0], 4)
    assert m == lo == hi == 0.5


def calls():
    return estimate.clean(pd.DataFrame(dict(
        key=['u0', 'u1', 'u2', 'u3', 'u4', 'u5'],
        call=['home', 'home', 'likely home', 'unclear', 'no building', 'non-home'],
        units=['1', '3', '', '', '', ''], extra_homes=['0', '1', '0', '0', '', '0'], same_building_dots=['1', '0', '0', '0', '0', '0'])),
        overrides={'u5': 'likely home'})


def test_clean_applies_overrides_and_numbers():
    c = calls()
    assert c.call.tolist()[-1] == 'likely home'
    assert c.extra_homes.tolist() == [0, 1, 0, 0, 0, 0] and np.isnan(c.units[2])


def test_point_units():
    c = calls()
    # u0 shares a single-unit house with one other point: 1/2; u1: 3 units + 1 extra home; u2, u5: 1 each
    assert estimate.point_units(c).tolist() == [0.5, 4, 1, 0, 0, 1]
    assert estimate.point_units(c, unclear_as=1).tolist() == [0.5, 4, 1, 1, 0, 1]
    assert estimate.point_units(c, unclear_as=1, single_unit=True).tolist() == [0.5, 2, 1, 1, 0, 1]


def test_correction_is_scaled_change():
    c = calls(); N = 60
    d, lo, hi = estimate.correction(c, N)
    m, mlo, mhi = estimate.fpc_mean(estimate.point_units(c, 1, single_unit=True), N)
    assert d == pytest.approx(N * m - N) and lo < d < hi


def test_unchecked_summary():
    s = estimate.unchecked(calls(), 60)
    assert s['n'] == 6 and s['N'] == 60
    assert s['share']['home'][0] == pytest.approx(4 / 6, abs=1e-6)
    assert s['calls'] == {'likely home': 2, 'home': 2, 'unclear': 1, 'no building': 1}
