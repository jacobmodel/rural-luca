"""Batches for the pinpoint check: every parcel called `add` that has county views, with the first check's call.
Writes $R/work/pinb_<k>.csv (key, extra, type, note; rows k, k+N, ...).
usage: R=out/palmdale_ca python pin_batches.py [N=6]"""
import json, os, sys
import pandas as pd
R = os.environ.get('R', 'out/palmdale_ca'); N = int(sys.argv[1]) if len(sys.argv) > 1 else 6
C = json.load(open(R + '/work/cands.json'))
P = pd.DataFrame(json.load(open(R + '/site/data/parcels.json')))
P = P[(P.luca_action == 'add') & P.key.isin(C)].rename(columns={'extra_type': 'type'})[['key', 'extra', 'type', 'note']]
for k in range(N): P.iloc[k::N].to_csv(f'{R}/work/pinb_{k}.csv', index=False)
print(len(P), 'parcels in', N, 'batches')
