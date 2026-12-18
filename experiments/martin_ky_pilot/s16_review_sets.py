# Step 16. Review sets (which spots get looked at). Reviews are done by eye or by the AI checker
# (prompts/ai_check.md) on panels from review_panels.py; the calls are written back as CSV.
# usage: s16_review_sets.py sample   -> W/sample.csv: 40 a spots + 30 b spots in the search zone (random_state 7)
#                                       (the pilot's first hand review; panels with sample_sheets.py)
#        s16_review_sets.py em       -> W/review2/keys.csv: 30 random e spots (random_state 11) + every m spot
#        s16_review_sets.py aicheck  -> W/aicheck/keys_all.csv (every e and a spot with chips) and 8 batches
#        s16_review_sets.py aicheck_bl -> W/aicheck/keys_bl.csv (every b and l spot with chips, in the site's row order;
#                                       run after step site) and 6 batches batch_bl_<i>.csv (every 6th key), as in the pilot
#        s16_review_sets.py aicheck_p -> W/aicheck/keys_p.csv (every p spot with chips, cand_p.csv order) and 4 batches
#                                       batch_p_<i>.csv (every 4th key). The label leaves out the FEMA class on purpose.
#        s16_review_sets.py lidar    -> W/lrev/keys.json: 30 l spots (random.seed(11) over the l spots that have
#                                       chips, in cand_l.csv order, as in the pilot)
import os, json, numpy as np, pandas as pd, geopandas as gpd, sys
from rlconfig import load, d, w
C = load(); M = C.metric_crs; P = C.proj_crs
mode = sys.argv[1]
if mode == 'sample':
    z = gpd.read_file(d(C, 'zone.gpkg')).to_crs(M).union_all()
    A = gpd.read_file(d(C, 'addr_scored.gpkg')); B = gpd.read_file(d(C, 'bldg40_scored.gpkg'))
    a = A[A.within(z) & ~(A.d_fp <= 30)].sample(40, random_state=7).copy(); a['sid'] = [f'A{i+1:02d}' for i in range(len(a))]
    b = B[B.centroid.within(z) & ~(B.d_addr <= 30)].sample(30, random_state=7).copy(); b['geometry'] = b.centroid; b['sid'] = [f'B{i+1:02d}' for i in range(len(b))]
    S = pd.concat([a.assign(kind='addr_no_fp')[['sid', 'kind', 'd_fp', 'd_fe', 'fe_kind', 'geometry']], b.assign(kind='bldg_no_addr')[['sid', 'kind', 'area', 'src', 'fe', 'd_addr', 'geometry']]])
    S = gpd.GeoDataFrame(S, crs=M).to_crs(P); S['x'] = S.geometry.x; S['y'] = S.geometry.y; S['key'] = S.sid
    S.drop(columns='geometry').to_csv(w(C, 'sample.csv'), index=False); print(len(S))
elif mode == 'em':
    os.makedirs(w(C, 'review2'), exist_ok=True)
    e = pd.read_csv(w(C, 'cand_e.csv')).sample(30, random_state=11)
    e['label'] = 'FEMA residential structure (ring), no address point within 30 m'
    m = pd.read_csv(w(C, 'det', 'a_model.csv'), index_col=0); m = m[m.mo == True]; mk = pd.DataFrame({'key': ['a%d' % i for i in m.index]})
    mk['label'] = 'Address point (ring); model building (green) within 30 m, no footprint, lidar or FEMA'
    k = pd.concat([e[['key', 'label']], mk]); k.to_csv(w(C, 'review2', 'keys.csv'), index=False); print(len(e), len(mk))
elif mode == 'aicheck':
    os.makedirs(w(C, 'aicheck'), exist_ok=True)
    e = pd.read_csv(w(C, 'cand_e.csv'))[['key']]; e['label'] = 'FEMA residential structure (ring), no address point within 30 m'
    A = gpd.read_file(w(C, 'addr_scored2.gpkg')); t = A[~(A.d_fp <= 30)]; a = pd.DataFrame({'key': ['a%d' % i for i in t.index]})
    a['label'] = 'Address point (ring), no building footprint within 30 m'
    k = pd.concat([e, a])
    ok = k.key.map(lambda x: os.path.exists(w(C, 'chips', f'{x}.json'))); print('missing chips', (~ok).sum()); k = k[ok]
    k.to_csv(w(C, 'aicheck', 'keys_all.csv'), index=False); print(len(k), (k.key.str[0] == 'e').sum(), (k.key.str[0] == 'a').sum())
    k = k.sample(frac=1, random_state=5).reset_index(drop=True)
    for i in range(8):
        b = k.iloc[i::8]; b.to_csv(w(C, 'aicheck', f'batch_{i}.csv'), index=False); print(i, len(b), (b.key.str[0] == 'e').sum())
elif mode == 'aicheck_bl':
    # needs the site's data/cand.json (step site): keys follow its row order, which the pilot's batches used
    os.makedirs(w(C, 'aicheck'), exist_ok=True)
    rows = json.load(open(os.path.join(C.OUT, 'site', 'data', 'cand.json')))
    LB = {'b': 'Building footprint (ring), no address point within 30 m', 'l': 'Lidar roof (ring) on no footprint map, no address point within 30 m'}
    k = pd.DataFrame([dict(key=r[0], label=LB[r[1]]) for r in rows if r[1] in LB])
    ok = k.key.map(lambda x: os.path.exists(w(C, 'chips', f'{x}.json'))); print('missing chips', (~ok).sum()); k = k[ok].reset_index(drop=True)
    k.to_csv(w(C, 'aicheck', 'keys_bl.csv'), index=False); print(len(k), (k.key.str[0] == 'b').sum(), (k.key.str[0] == 'l').sum())
    for i in range(6):
        bt = k.iloc[i::6]; bt.to_csv(w(C, 'aicheck', f'batch_bl_{i}.csv'), index=False); print(i, len(bt))
elif mode == 'aicheck_p':
    os.makedirs(w(C, 'aicheck'), exist_ok=True)
    k = pd.read_csv(w(C, 'cand_p.csv'))[['key']]; k['label'] = 'Address point (ring) with a building footprint within 30 m'
    ok = k.key.map(lambda x: os.path.exists(w(C, 'chips', f'{x}.json'))); print('missing chips', (~ok).sum()); k = k[ok].reset_index(drop=True)
    k.to_csv(w(C, 'aicheck', 'keys_p.csv'), index=False); print(len(k))
    for i in range(4):
        bt = k.iloc[i::4]; bt.to_csv(w(C, 'aicheck', f'batch_p_{i}.csv'), index=False); print(i, len(bt))
elif mode == 'lidar':
    os.makedirs(w(C, 'lrev'), exist_ok=True)
    import random
    L = [k for k in pd.read_csv(w(C, 'cand_l.csv')).key if os.path.exists(w(C, 'chips', f'{k}.json'))]
    random.seed(11); S = random.sample(L, 30)
    json.dump(S, open(w(C, 'lrev', 'keys.json'), 'w')); print(len(S))
