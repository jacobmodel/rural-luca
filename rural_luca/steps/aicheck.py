"""Merge the AI calls on the five queues and summarise them by source agreement and census block.
in:  W/aicheck/calls_<i>.csv (or calls_all.csv), calls_bl_<i>.csv (or calls_bl.csv), calls_p_<i>.csv (or calls_p.csv),
     columns key, call, model_outline, best_view, note (prompts/ai_check.md)
out: W/aicheck/calls_all.csv (all queues), a_calls.csv, e_calls.csv, block_homes.csv (GEOID20, eh = FEMA no-address
     structures called home or likely home, eu = called unclear)
"""
import glob, os

from ..rules import HOME, fema_confirmed


def files(C):
    a = lambda *p: C.w('aicheck', *p)
    fs = sorted(glob.glob(a('calls_[0-9]*.csv'))) or [a('calls_all.csv')]
    fs += sorted(glob.glob(a('calls_bl_[0-9]*.csv'))) or [a('calls_bl.csv')]
    fs += sorted(glob.glob(a('calls_p_[0-9]*.csv'))) or [a('calls_p.csv')]
    return [f for f in fs if os.path.exists(f)]


def tab(df, by):
    g = df.groupby(by).agg(n=('h', 'size'), home=('h', 'sum'), unclear=('u', 'sum'))
    g['no_building'] = df.groupby(by).call.apply(lambda s: (s == 'no building').sum())
    g['non_home'] = df.groupby(by).call.apply(lambda s: (s == 'non-home').sum())
    return g


def run(C):
    import numpy as np, pandas as pd, geopandas as gpd
    CA = pd.concat([pd.read_csv(f)[['key', 'call', 'model_outline', 'best_view', 'note']] for f in files(C)]).drop_duplicates('key', keep='last')
    print('calls by queue:', CA.groupby(CA.key.str[0]).call.value_counts().unstack(fill_value=0).to_dict('index'))
    KF = [C.w('aicheck', f) for f in ('keys_all.csv', 'keys_bl.csv', 'keys_p.csv') if os.path.exists(C.w('aicheck', f))]
    if KF:
        miss = sorted(set(pd.concat([pd.read_csv(f) for f in KF]).key) - set(CA.key)); print('calls', len(CA), 'missing', len(miss), miss[:10])
    CA.to_csv(C.w('aicheck', 'calls_all.csv'), index=False)

    CA['h'] = CA.call.isin(HOME); CA['u'] = CA.call.eq('unclear')
    E = CA[CA.key.str[0] == 'e'].set_index('key'); A = CA[CA.key.str[0] == 'a'].set_index('key')
    es = pd.read_csv(C.w('det', 'e_scored.csv')).set_index('ekey')
    E = E.join(es[['fp', 'lidar', 'model', 'SQMETERS', 'VAL_METHOD']]); E['conf'] = fema_confirmed(E.fp, E.lidar, E.model)
    am = pd.read_csv(C.w('det', 'a_model.csv'), index_col=0); am.index = 'a' + am.index.astype(str); A = A.join(am)
    print('queue e calls:', E.call.value_counts().to_dict()); print(tab(E, ['fp', 'lidar', 'model']))
    print('queue a calls:', A.call.value_counts().to_dict()); print(tab(A, 'mo'))

    # FEMA homes per census block
    E = E.join(pd.read_csv(C.w('cand_e.csv')).set_index('key'))
    g = gpd.GeoDataFrame(E, geometry=gpd.points_from_xy(E.x, E.y), crs=C.proj_crs)
    bk = gpd.read_file(C.d('blocks_cmp.gpkg'))[['GEOID20', 'geometry']].to_crs(C.proj_crs)
    g = gpd.sjoin(g, bk, how='left', predicate='within')
    b = g.groupby('GEOID20').agg(eh=('h', 'sum'), eu=('u', 'sum')).reset_index()
    bd = pd.read_csv(C.w('det', 'blocks_luca_fema.csv'), dtype={'GEOID20': str}).merge(b, on='GEOID20', how='left').fillna({'eh': 0, 'eu': 0})
    bd[['eh', 'eu']] = bd[['eh', 'eu']].astype(int)
    print('FEMA homes', int(bd.eh.sum()), 'unclear', int(bd.eu.sum()), 'not placed in a block', int(g.GEOID20.isna().sum()))
    print('homes in blocks with points >= Census units', int(bd.loc[bd.nad >= bd.luca, 'eh'].sum()),
          '; could be taken up where Census is higher', int(np.minimum(bd.eh, (bd.luca - bd.nad).clip(lower=0)).sum()))
    nh = int(A.call.isin(['no building', 'non-home']).sum())
    print('net points - units (blocks only)', int(bd.nad.sum() - bd.luca.sum()),
          '; points - non-home points + FEMA homes - units', int(bd.nad.sum() - nh + bd.eh.sum() - bd.luca.sum()))
    bd[['GEOID20', 'eh', 'eu']].to_csv(C.w('aicheck', 'block_homes.csv'), index=False)
    E.reset_index().drop(columns='geometry', errors='ignore').to_csv(C.w('aicheck', 'e_calls.csv'), index=False)
    A.reset_index().to_csv(C.w('aicheck', 'a_calls.csv'), index=False)
