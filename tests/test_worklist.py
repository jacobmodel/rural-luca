import numpy as np
import pandas as pd

from rural_luca import worklist as wl

FT = 3937 / 1200


def rows():
    # E1 and B2 are one building (5 m apart); L3 is 200 m away; A4 is an address 60 m from E1 with no building;
    # P5 is an address at a non-home; E6 is outside every block.
    m = FT
    return pd.DataFrame(dict(
        key=['E1', 'B2', 'L3', 'A4', 'P5', 'E6'],
        x=[0, 5 * m, 200 * m, 60 * m, 500 * m, 900 * m], y=[0, 0, 0, 0, 0, 0],
        ai_call=['home', 'home', 'unclear', 'no building', 'non-home', 'home'],
        ai_check=['full'] * 6,
        block_geoid20=['b1', 'b1', 'b1', 'b1', 'b2', None]))


def test_spots_join_structures_within_15_m():
    C = rows(); sid, prim, same = wl.spots(C, FT)
    assert sid.tolist() == ['SE1', 'SE1', 'SL3', 'SA4', 'SP5', 'SE6']
    assert prim.tolist() == [1, 0, 1, 1, 1, 1]
    assert same.tolist() == ['B2', 'E1', '', '', '', '']


def test_actions_with_point_move():
    C = rows(); C['spot_id'], C['primary'], C['same_spot_as'] = wl.spots(C, FT)
    a = wl.actions(C, FT, 'Martin County').tolist()
    assert a[0] == 'Move E911 point: A4 probably belongs here'
    assert a[1] == 'Same building as E1: see that row'
    assert a[2] == 'Look closer: unclear'
    assert a[3] == 'Check E911 point: probably belongs to E1, 60 m away'
    assert a[4] == 'Check E911 point: not a home (possible delete if on the MAF)'
    assert a[5] == 'Outside Martin County: no action here'


def test_actions_add_when_no_point_nearby():
    C = rows().iloc[[0, 1, 2]].reset_index(drop=True)
    C['spot_id'], C['primary'], C['same_spot_as'] = wl.spots(C, FT)
    assert wl.actions(C, FT, 'X')[0] == 'Possible add: home with no address point'


def blocks():
    return pd.DataFrame(dict(GEOID20=['b1', 'b2', 'b3'], luca=[3, 5, 2], nad=[4, 4, 2]))


def worklist():
    C = pd.DataFrame(dict(key=['E1', 'B2', 'A3', 'E4'], primary=1, ai_call=['home', 'home', 'no building', 'unclear'],
                          block_geoid20=['b1', 'b2', 'b2', 'b3'], spot_id=['SE1', 'SB2', 'SA3', 'SE4'],
                          suggested_action=['Possible add: home with no address point', 'Possible add: home with no address point',
                                            'Check E911 point: no building (possible delete if on the MAF)', 'Look closer: unclear']))
    return C


def test_block_counts_and_bridge():
    bd = wl.block_counts(blocks(), worklist())
    assert bd.likely_adds.tolist() == [1, 1, 0] and bd.points_no_home.tolist() == [0, 1, 0]
    assert bd.homes_at_points.tolist() == [4, 3, 2] and bd.net_vs_maf.tolist() == [2, -1, 0]
    br = wl.bridge(bd, worklist(), ung=2, unchecked_points=7)
    assert br['maf'] == 12 and br['net'] == 1 - 2 and br['adds'] == 2 and br['unclear'] == 1
    assert br['maf_higher_blocks'] == 1 and br['maf_higher_units'] == 1 and br['unchecked_points'] == 7


def test_tier_counts_only_given_adds():
    bd = wl.block_counts(blocks(), worklist()); C = worklist()
    t0 = wl.tier(bd, C.iloc[0:0], 2, 12); t1 = wl.tier(bd, C.iloc[:2], 2, 12)
    assert t0['adds'] == 0 and t0['likely_homes'] == 9 and t0['net'] == 9 - 10 - 2
    assert t1['adds'] == 2 and t1['net'] == wl.bridge(bd, C, 2, 0)['net']
    assert t0['maf_higher_blocks'] == 1 and t0['maf_higher_units'] == 2


def test_single_unit_gaps_martin_numbers():
    br = dict(maf=5162, homes_at_points=5516, tiers={'4': dict(adds=95), '3': dict(adds=159)})
    su = dict(apt_units=330, apt_points=48, sample_corr=[-436, -579, -293])
    g = wl.single_unit_gaps(br, su, official_units=300)
    assert (g['maf_su'], g['pts_su'], g['gap0'], g['half']) == (4862, 5468, 170, 143)
    assert g['gap45'] == 170 + 95 and g['gap3'] == 170 + 159
    assert wl.single_unit_gaps(br, su)['maf_su'] == 5162 - 330


def test_per_block_zero_fill():
    assert wl.per_block(worklist(), pd.Series(['b2', 'b9'])).tolist() == [2, 0]
