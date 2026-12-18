"""From AI calls to a LUCA worklist: spots, suggested actions, per-block counts and the bottom line.

Pure pandas/numpy (plus scipy's KD-tree); steps/exports.py does the reading and writing. Keys are upper case
here (E12, B40, L7, A3, P9); `x`, `y` are proj_crs units and `ft` is proj units per metre.
"""
import re

import pandas as pd

from .rules import HOME

STRUCT = ('E', 'B', 'L')        # queues whose spot is a structure; a spot is one building
POINT = ('A', 'P')              # queues whose spot is an address point
PRIORITY = {'E': 0, 'B': 1, 'L': 2}
ADD = 'Possible add'


def spots(C, ft, radius_m=15):
    """Structure rows (e, b, l) within radius_m of each other are one spot (single-linkage). The primary row of a
    spot is FEMA before footprint before lidar, then a full check before a sample, then key. Address rows are
    their own spot. Returns spot_id, primary, same_spot_as (Series aligned with C)."""
    from scipy.spatial import cKDTree
    q = C.key.str[0]; S = C.index[q.isin(STRUCT)].values
    par = {i: i for i in S}

    def root(a):
        while par[a] != a: par[a] = par[par[a]]; a = par[a]
        return a
    if len(S):
        for a, b in cKDTree(C.loc[S, ['x', 'y']].values).query_pairs(radius_m * ft): par[root(S[a])] = root(S[b])
    groups = {}
    for i in S: groups.setdefault(root(i), []).append(i)
    sid = pd.Series('', index=C.index, dtype=object); prim = pd.Series(1, index=C.index); same = pd.Series('', index=C.index, dtype=object)
    for mem in groups.values():
        mem = sorted(mem, key=lambda j: (PRIORITY[C.key[j][0]], C.ai_check[j] != 'full', C.key[j]))
        for j in mem:
            sid[j] = 'S' + C.key[mem[0]]; prim[j] = int(j == mem[0]); same[j] = ';'.join(C.key[m] for m in mem if m != j)
    pts = C.index[q.isin(POINT)]
    sid[pts] = 'S' + C.key[pts]
    return sid, prim, same


def actions(C, ft, county_name, move_m=100):
    """One suggested action per row (needs key, x, y, ai_call, primary, spot_id, block_geoid20).
    - structures: possible add (home), look closer (unclear), not a home, or 'same building as' the primary;
    - address points with no home: an E911 point to check, unless a possible add lies within move_m, in which
      case the point probably belongs to it and that add becomes a point move;
    - rows outside the county's 2020 blocks: no action here."""
    from scipy.spatial import cKDTree
    q = C.key.str[0]
    home = C[q.isin(STRUCT) & (C.primary == 1) & C.ai_call.isin(HOME)]
    tree = cKDTree(home[['x', 'y']].values) if len(home) else None
    act = []
    for r in C.itertuples():
        t, c = r.key[0], r.ai_call
        if t in STRUCT:
            if not r.primary: a = f'Same building as {r.spot_id[1:]}: see that row'
            elif c in HOME: a = f'{ADD}: home with no address point'
            elif c == 'unclear': a = 'Look closer: unclear'
            elif c == 'not checked': a = 'Not checked'
            else: a = 'No MAF action: not a home'
        elif c in HOME: a = 'No MAF action: address has a home'
        elif c == 'unclear': a = 'Look closer: unclear'
        else:
            # a p point sits at a building: only a points, or p points with no building, can be a misplaced point
            dd, ii = tree.query([r.x, r.y]) if tree is not None and (t == 'A' or c == 'no building') else (1e9, None)
            if dd <= move_m * ft: a = f'Check E911 point: probably belongs to {home.key.iloc[ii]}, {int(round(dd / ft))} m away'
            elif c == 'no building': a = 'Check E911 point: no building (possible delete if on the MAF)'
            else: a = 'Check E911 point: not a home (possible delete if on the MAF)'
        act.append(a)
    act = pd.Series(act, index=C.index)
    pos = {k: i for i, k in zip(C.index, C.key)}
    for j, a in list(act.items()):      # a home whose E911 point sits off the house has an address: point move, not add
        m = re.search(r'probably belongs to (\w+)', a)
        if m:
            h = pos[m.group(1)]
            if act[h].startswith(ADD): act[h] = f'Move E911 point: {C.key[j]} probably belongs here'
            elif act[h].startswith('Move E911 point'): act[h] += f' (also {C.key[j]})'
    act[C.block_geoid20.isna()] = f'Outside {county_name}: no action here'
    return act


def per_block(df, blocks):
    """Rows of df per block, aligned with the GEOID20 Series `blocks` (0 where none)."""
    return blocks.map(df.groupby('block_geoid20').size()).fillna(0).astype(int)


def block_counts(bd, C):
    """Add the worklist counts to the block table bd (GEOID20, luca, nad, ...): likely_adds, points_no_home,
    unclear structures and points, adds by source, homes_at_points = nad - points_no_home,
    likely_homes = homes_at_points + likely_adds, net_vs_maf = likely_homes - luca."""
    g = bd.GEOID20; s = C.suggested_action
    adds = C[s.str.startswith(ADD)]
    no_home = C[s.str.startswith('Check E911') & ~s.str.contains('probably belongs')]
    unc = C[(C.primary == 1) & (C.ai_call == 'unclear')]
    bd['likely_adds'] = per_block(adds, g)
    bd['points_no_home'] = per_block(no_home, g)
    bd['unclear'] = per_block(unc[unc.key.str[0].isin(STRUCT)], g)
    bd['unclear_points'] = per_block(unc[unc.key.str[0].isin(POINT)], g)
    for t, nm in [('E', 'fema'), ('B', 'footprint'), ('L', 'lidar')]:
        bd[f'adds_{nm}'] = per_block(adds[adds.key.str[0] == t], g)
    bd['homes_at_points'] = bd.nad - bd.points_no_home
    bd['likely_homes'] = bd.homes_at_points + bd.likely_adds
    bd['net_vs_maf'] = bd.likely_homes - bd.luca
    return bd


def bridge(bd, C, ung, unchecked_points):
    """The bottom line: Census list (MAF) vs likely homes, county-wide. ung: Census units not yet placed in a
    block, which count in the MAF total and come off the net."""
    s = C.suggested_action
    no_home = C[s.str.startswith('Check E911') & ~s.str.contains('probably belongs')]
    unc_all = C[(C.primary == 1) & (C.ai_call == 'unclear')]
    unc = unc_all[unc_all.key.str[0].isin(STRUCT)]; uncp = unc_all[unc_all.key.str[0].isin(POINT)]
    over = bd[bd.net_vs_maf < 0]; out = C.block_geoid20.isna()
    br = dict(maf=int(bd.luca.sum()) + ung, ungeocoded=ung, points=int(bd.nad.sum()), points_no_home=int(bd.points_no_home.sum()),
              homes_at_points=int(bd.homes_at_points.sum()), adds=int(bd.likely_adds.sum()),
              adds_fema=int(bd.adds_fema.sum()), adds_footprint=int(bd.adds_footprint.sum()), adds_lidar=int(bd.adds_lidar.sum()),
              likely_homes=int(bd.likely_homes.sum()), net=int(bd.net_vs_maf.sum()) - ung,
              unclear=int(len(unc[unc.block_geoid20.notna()])), unclear_spots=int(len(unc)), unclear_points=int(len(uncp[uncp.block_geoid20.notna()])),
              misplaced=int(s.str.startswith('Move E911 point').sum()), misplaced_points=int(s.str.contains('probably belongs to').sum()),
              maf_higher_blocks=int(len(over)), maf_higher_units=int(-over.net_vs_maf.sum()),
              nobuilding=int((no_home.ai_call == 'no building').sum()), nonhome=int((no_home.ai_call == 'non-home').sum()),
              spots=int(C.spot_id.nunique()), rows=int(len(C)),
              notchecked=int(((C.primary == 1) & (C.ai_call == 'not checked')).sum()))
    br['net_pct'] = round(100 * br['net'] / br['maf'])
    br['outside'] = int((out & (C.primary == 1)).sum()); br['outside_homes'] = int((out & (C.primary == 1) & C.ai_call.isin(HOME)).sum())
    br['nonhome_spots'] = int((s == 'No MAF action: not a home').sum())
    pi = no_home[no_home.block_geoid20.notna()]
    br['points_no_home_nofp'] = int((pi.key.str[0] == 'A').sum()); br['points_no_home_atbldg'] = int((pi.key.str[0] == 'P').sum())
    P_ = C[C.key.str[0] == 'P']; br['p_checked'] = int(len(P_)); br['p_home'] = int(P_.ai_call.isin(HOME).sum())
    br['unchecked_points'] = int(unchecked_points)
    return br


def tier(bd, adds, ung, maf):
    """The estimate when only `adds` (a subset of the possible adds) count: per-block net = homes at points + adds
    in the block - Census units; the county net subtracts the units not yet placed in a block."""
    n = per_block(adds, bd.GEOID20); net_b = bd.homes_at_points + n - bd.luca; ov = net_b[net_b < 0]
    t = dict(adds=int(n.sum()), adds_fema=int((adds.key.str[0] == 'E').sum()), adds_footprint=int((adds.key.str[0] == 'B').sum()),
             adds_lidar=int((adds.key.str[0] == 'L').sum()), likely_homes=int((bd.homes_at_points + n).sum()), net=int(net_b.sum()) - ung,
             maf_higher_blocks=int(len(ov)), maf_higher_units=int(-ov.sum()))
    t['net_pct'] = round(100 * t['net'] / maf)
    return t


def single_unit_gaps(br, su, official_units=None):
    """Gap for single-unit housing: apartment units come off the Census list (the official count if known, else
    the AI count) and apartment address points off the homes; the sample correction for the unchecked points is
    added, then the possible adds of a tier. su: output of steps/single_unit.py."""
    units = official_units if official_units is not None else su['apt_units']
    maf_su = br['maf'] - units; pts_su = br['homes_at_points'] - su['apt_points']
    corr, lo, hi = su['sample_corr']
    base = pts_su + corr - maf_su
    g = dict(apt_units_used=int(units), maf_su=int(maf_su), pts_su=int(pts_su), sample_corr=su['sample_corr'], gap0=round(base), half=round(corr - lo))
    for t, k in (('4', 'gap45'), ('3', 'gap3'), ('5', 'gap5'), ('1', 'gap_all')):
        if t in br.get('tiers', {}): g[k] = round(base + br['tiers'][t]['adds'])
    return g
