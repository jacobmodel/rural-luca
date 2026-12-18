"""The LUCA tagger's tags on the possible adds, in review order: the final tagging step (prompts/luca_tags.md).
Pass 1 tags each add: structure, lived_in (1-5), luca_action, confidence, note. Pass 2 asks one question of every
dwelling (any action but 'no action') with an address point 30-60 m away: is that point its own? own -> possible
duplicate; unsure -> add, check location; other -> add.
Order: LUCA action (add, add with location check, possible duplicate, no action), lived-in score (high first),
confidence, then the occupancy rank (step rank) if there is one.
in:  W/aicheck/tags_batch_<i>.csv (step adds), tags_calls_<i>.csv (or tags_calls.csv); pass 2: loc_batch_<i>.csv
     (written here), loc_calls_<i>.csv (or loc_calls.csv)
out: W/aicheck/tags.csv (then the exports are refreshed); for pass 2: loc_batch_<i>.csv, loc_panels/, PROMPT_luca_tags.md
"""
import glob, os

from ..checks import NeedsCalls, calls, render

ACT = ['add', 'add, check location', 'possible duplicate', 'no action']
ST = ['house', 'mobile home', 'cabin', 'camper/RV', 'converted outbuilding', 'second home on occupied lot', 'outbuilding', 'commercial/other', 'no building']
DOT = {'other': 'add', 'unsure': 'add, check location', 'own': 'possible duplicate'}
LOC_M = (30, 60)


def validate(T):
    bad = T[~T.luca_action.isin(ACT) | ~T.structure.isin(ST) | ~T.lived_in.isin([1, 2, 3, 4, 5]) | ~T.confidence.isin(['high', 'medium', 'low'])]
    assert bad.empty, bad.to_string()


def loc_keys(T, B):
    """Dwellings with an address point 30-60 m away: they get the location question."""
    import pandas as pd
    M = T.merge(B[['key', 'nearest_address_m']], on='key'); d = pd.to_numeric(M.nearest_address_m, errors='coerce')
    return M[(M.luca_action != 'no action') & d.between(*LOC_M)][['key', 'structure', 'nearest_address_m']]


def apply_location(T, L):
    """Second pass: rewrite the action of each dwelling from its nearby-point answer (no answer: add)."""
    assert L['dot'].isin(list(DOT)).all(), L[~L['dot'].isin(list(DOT))]
    T = T.assign(first_action=T.luca_action).merge(L[['key', 'dot', 'note']].rename(columns={'note': 'dot_note'}), on='key', how='left')
    dw = T.luca_action != 'no action'
    T.loc[dw, 'luca_action'] = T.loc[dw, 'dot'].map(DOT).fillna('add')
    has = T['dot'].notna()
    T.loc[has, 'note'] = T.note + ' | Nearby address point: ' + T['dot'] + ' (' + T.dot_note.fillna('') + ')'
    return T


def order(T):
    """Review order: action, lived-in (high first), confidence, earlier occupancy rank; adds add_rank."""
    T = T.assign(_a=T.luca_action.map(ACT.index), _c=T.confidence.map({'high': 0, 'medium': 1, 'low': 2}))
    T = T.sort_values(['_a', 'lived_in', '_c', 'old_rank'], ascending=[True, False, True, True]).reset_index(drop=True)
    T['add_rank'] = T.index + 1
    return T


def location_set(C, Lk):
    """Write the location-pass batches and panels for the keys in Lk."""
    import geopandas as gpd, pandas as pd
    from ..imagery import ortho_index
    from ..panels import location
    n = C.review.batches.get('loc', 2)
    for i in range(n): Lk.iloc[i::n].to_csv(C.w('aicheck', f'loc_batch_{i}.csv'), index=False)
    xy = pd.read_csv(C.w('aicheck', 'adds_keys.csv')).set_index('key')
    out = C.w('aicheck', 'loc_panels'); os.makedirs(out, exist_ok=True)
    P = C.proj_crs; OR = ortho_index(C, P)
    AD = gpd.read_file(C.w('addr_scored2.gpkg')).to_crs(P)[['geometry']]; FP = gpd.read_file(C.w('bldg_scored2.gpkg')).to_crs(P)[['geometry']]
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(C.workers) as ex:
        list(ex.map(lambda k: location(k, *xy.loc[k, ['x', 'y']], OR, AD, FP, C.FT, out), Lk.key))
    print('location pass:', len(Lk), 'keys in', n, 'batches')


def run(C):
    import pandas as pd
    B = pd.concat([pd.read_csv(f, dtype=str) for f in sorted(glob.glob(C.w('aicheck', 'tags_batch_*.csv')))])
    T = calls(C, 'tags_calls_[0-9]*.csv', 'tags_calls.csv')
    if T is None: raise NeedsCalls('tags_calls_<i>.csv')
    T['key'] = T.key.str.strip().str.lower(); T = T.drop_duplicates('key', keep='last'); T['lived_in'] = pd.to_numeric(T.lived_in)
    missing = set(B.key) - set(T.key); assert not missing, f'untagged: {sorted(missing)}'
    validate(T)
    Lk = loc_keys(T, B)
    if len(Lk):
        L = calls(C, 'loc_calls_[0-9]*.csv', 'loc_calls.csv')
        if L is None:
            location_set(C, Lk); render(C, 'luca_tags', 'luca_tags', batches=C.review.batches.tags)
            raise NeedsCalls('loc_calls_<i>.csv (location pass)')
        L['key'] = L.key.str.strip().str.lower(); L = L.drop_duplicates('key', keep='last')
        assert set(Lk.key) <= set(L.key), f'location pass missing: {sorted(set(Lk.key) - set(L.key))}'
        T = apply_location(T, L); print(pd.crosstab(T.first_action, T.luca_action).to_string())
    rk = C.w('aicheck', 'ranked_adds.csv')
    old = pd.read_csv(rk)[['key', 'add_rank']].rename(columns={'add_rank': 'old_rank'}) if os.path.exists(rk) else pd.DataFrame(columns=['key', 'old_rank'])
    T = order(T.merge(B[['key', 'how_found']], on='key').merge(old, on='key', how='left'))
    T = T.rename(columns={'luca_action': 'tag_luca_action', 'lived_in': 'tag_lived_in', 'structure': 'tag_structure', 'how_found': 'tag_how_found',
                          'confidence': 'tag_confidence', 'note': 'tag_note'})
    T[['key', 'add_rank', 'tag_luca_action', 'tag_lived_in', 'tag_structure', 'tag_how_found', 'tag_confidence', 'tag_note']].to_csv(C.w('aicheck', 'tags.csv'), index=False)
    print(len(T)); print(pd.crosstab(T.tag_structure, T.tag_luca_action, margins=True).to_string())
