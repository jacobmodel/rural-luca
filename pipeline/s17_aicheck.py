# Merge the full AI check (queues a and e, then b and l) and summarise it by source agreement and census block.
# Input:  W/aicheck/calls_<i>.csv (a/e batches) or W/aicheck/calls_all.csv, plus W/aicheck/calls_bl_<i>.csv (b/l batches)
#         or W/aicheck/calls_bl.csv, and W/aicheck/calls_p_<i>.csv (p batches) or calls_p.csv, all from prompts/ai_check.md.
#         For Martin, copy data/martin_ky/aicheck_calls.csv to calls_all.csv, aicheck_bl_calls.csv to calls_bl.csv and
#         aicheck_p_calls.csv to calls_p.csv.
# Output: W/aicheck/calls_all.csv, a_calls.csv, e_calls.csv, block_homes.csv (GEOID20, eh = FEMA no-address
#         structures called home or likely home, eu = called unclear). build_site.py reads calls_all and block_homes.
import os, sys, glob, json
import numpy as np, pandas as pd, geopandas as gpd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rlconfig import load, d, w

C = load(); P = C.proj_crs; A_DIR = w(C, 'aicheck'); os.makedirs(A_DIR, exist_ok=True)
fs = sorted(glob.glob(os.path.join(A_DIR, 'calls_[0-9]*.csv'))) or [os.path.join(A_DIR, 'calls_all.csv')]
fs += sorted(glob.glob(os.path.join(A_DIR, 'calls_bl_[0-9]*.csv'))) or glob.glob(os.path.join(A_DIR, 'calls_bl.csv'))
fs += sorted(glob.glob(os.path.join(A_DIR, 'calls_p_[0-9]*.csv'))) or glob.glob(os.path.join(A_DIR, 'calls_p.csv'))
CA = pd.concat([pd.read_csv(f)[['key', 'call', 'model_outline', 'best_view', 'note']] for f in fs if os.path.exists(f)])
CA = CA.drop_duplicates('key', keep='last')
print('calls by queue:', CA.groupby(CA.key.str[0]).call.value_counts().unstack(fill_value=0).to_dict('index'))
KF = [f for f in ('keys_all.csv', 'keys_bl.csv', 'keys_p.csv') if os.path.exists(os.path.join(A_DIR, f))]
K = pd.concat([pd.read_csv(os.path.join(A_DIR, f)) for f in KF]) if KF else None
if K is not None:
    miss = sorted(set(K.key) - set(CA.key))
    print('calls', len(CA), 'missing', len(miss), miss[:10])
CA.to_csv(os.path.join(A_DIR, 'calls_all.csv'), index=False)

HOME = {'home', 'likely home'}
CA['h'] = CA.call.isin(HOME); CA['u'] = CA.call.eq('unclear')
E = CA[CA.key.str[0] == 'e'].set_index('key'); A = CA[CA.key.str[0] == 'a'].set_index('key')
es = pd.read_csv(w(C, 'det', 'e_scored.csv')).set_index('ekey')
E = E.join(es[['fp', 'lidar', 'model', 'SQMETERS', 'VAL_METHOD']])
E['conf'] = E.fp | E.lidar | E.model
am = pd.read_csv(w(C, 'det', 'a_model.csv'), index_col=0); am.index = 'a' + am.index.astype(str); A = A.join(am)

def tab(df, by):
    g = df.groupby(by).agg(n=('h', 'size'), home=('h', 'sum'), unclear=('u', 'sum'))
    g['no_building'] = df.groupby(by).call.apply(lambda s: (s == 'no building').sum())
    g['non_home'] = df.groupby(by).call.apply(lambda s: (s == 'non-home').sum())
    return g
print('queue e calls:', E.call.value_counts().to_dict())
print(tab(E, ['fp', 'lidar', 'model']))
print('queue a calls:', A.call.value_counts().to_dict())
print(tab(A, 'mo'))

# FEMA homes per census block
ce = pd.read_csv(w(C, 'cand_e.csv')).set_index('key'); E = E.join(ce)
g = gpd.GeoDataFrame(E, geometry=gpd.points_from_xy(E.x, E.y), crs=P)
bk = gpd.read_file(d(C, 'blocks_cmp.gpkg'))[['GEOID20', 'geometry']].to_crs(P)
g = gpd.sjoin(g, bk, how='left', predicate='within')
b = g.groupby('GEOID20').agg(eh=('h', 'sum'), eu=('u', 'sum')).reset_index()
bd = pd.read_csv(w(C, 'det', 'blocks_luca_fema.csv'), dtype={'GEOID20': str}).merge(b, on='GEOID20', how='left').fillna({'eh': 0, 'eu': 0})
bd[['eh', 'eu']] = bd[['eh', 'eu']].astype(int)
print('FEMA homes', int(bd.eh.sum()), 'unclear', int(bd.eu.sum()), 'not placed in a block', int(g.GEOID20.isna().sum()))
print('homes in blocks with points >= Census units', int(bd.loc[bd.nad >= bd.luca, 'eh'].sum()),
      '; could be taken up where Census is higher', int(np.minimum(bd.eh, (bd.luca - bd.nad).clip(lower=0)).sum()))
nh = int(A.call.isin(['no building', 'non-home']).sum())
print('net points - units (blocks only)', int(bd.nad.sum() - bd.luca.sum()),
      '; same both ways: points - non-home points + FEMA homes - units', int(bd.nad.sum() - nh + bd.eh.sum() - bd.luca.sum()),
      '(subtract the ungeocoded Census units for the county figure)')
bd[['GEOID20', 'eh', 'eu']].to_csv(os.path.join(A_DIR, 'block_homes.csv'), index=False)
E.reset_index().drop(columns='geometry', errors='ignore').to_csv(os.path.join(A_DIR, 'e_calls.csv'), index=False)
A.reset_index().to_csv(os.path.join(A_DIR, 'a_calls.csv'), index=False)
