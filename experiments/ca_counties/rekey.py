"""Carry AI calls made on an earlier checked set (work/sample_pre.csv, cands_pre.json, calls in work/calls_pre/*.csv) over to
the current one (work/sample.csv, cands_all.json) by parcel. A parcel is re-checked when it is new to the set or its
numbered buildings changed (e.g. lidar roofs added once the lidar pass finished).
Writes work/calls_r.csv (carried calls, new keys) and work/batch_x.csv (parcels still to check).
usage: COUNTY=napa python rekey.py"""
import glob, json, os, sys
import pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import p

old = pd.read_csv(p('work', 'sample_pre.csv'), dtype={'ain': str}).set_index('key').ain
new = pd.read_csv(p('work', 'sample.csv'), dtype={'ain': str})
co, cn = json.load(open(p('work', 'cands_pre.json'))), json.load(open(p('work', 'cands_all.json')))
sig = lambda v: (v['m'], v['par'][:4], sorted((b['t'], b['a']) for b in v['b']))   # same view square and same numbered buildings
C = pd.concat([pd.read_csv(f, dtype=str, keep_default_na=False, on_bad_lines='skip') for f in sorted(glob.glob(p('work', 'calls_pre', 'calls_*.csv')))])
C = C[C.key.str.match(r'^P\d{4}$', na=False) & C.note.notna()]
C = C.drop_duplicates('key', keep='last'); C['ain'] = C.key.map(old); C = C.set_index('ain')
okey = {a: k for k, a in old.items()}
keep = [r.key for r in new.itertuples() if r.ain in C.index and sig(co[okey[r.ain]]) == sig(cn[r.key])]
R = C.loc[new.set_index('key').ain.loc[keep]].assign(key=keep).reset_index(drop=True); R.to_csv(p('work', 'calls_r.csv'), index=False)
B = pd.read_csv(p('work', 'batch_all.csv')); B[~B.key.isin(keep)].to_csv(p('work', 'batch_x.csv'), index=False)
print(len(R), 'calls carried over;', (~B.key.isin(keep)).sum(), 'to check in batch_x.csv')
