import numpy as np
import pandas as pd

from rural_luca import rules

nan = np.nan


def test_no_match_treats_nan_as_nothing_found():
    d = pd.Series([0, 29.9, 30, 30.1, nan])
    assert list(rules.no_match(d)) == [False, False, False, True, True]


def test_queues():
    assert list(rules.queue_a(pd.Series([10, 31, nan]))) == [False, True, True]
    assert list(rules.queue_b(pd.Series([10, 31, nan]))) == [False, True, True]
    # lidar: no footprint within 3 m, no address within 30 m, 40 m2+
    l = rules.queue_l(pd.Series([2, 4, 4, nan]), pd.Series([50, 50, 20, nan]), pd.Series([60, 39, 60, 40]))
    assert list(l) == [False, False, False, True]
    p = rules.queue_p(pd.Series([5, 5, 5, 40]), pd.Series(['Residential', 'Commercial', None, 'Commercial']))
    assert list(p) == [False, True, True, False]


def test_unchecked_and_p_split_the_points_at_a_footprint():
    d = pd.Series([5, 5, 5, 40]); k = pd.Series(['Residential', 'Assembly', None, 'Residential'])
    u, p = rules.unchecked(d, k), rules.queue_p(d, k)
    assert list(u) == [True, False, False, False]
    assert not (u & p).any() and list(u | p) == list(d <= rules.R)


def test_model_only_and_fema_confirmed():
    mo = rules.model_only(pd.Series([True, True, True, False]), pd.Series([nan, 10, nan, nan]), pd.Series([nan, nan, 20, nan]))
    assert list(mo) == [True, False, False, False]
    assert list(rules.fema_confirmed(pd.Series([True, False, False]), pd.Series([False, False, True]), pd.Series([False, False, False]))) == [True, False, True]
