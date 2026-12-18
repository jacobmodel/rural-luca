"""Batches for the 4-inch re-check: every sampled parcel, in order, about 54 a batch.
Writes $R/work/batch2_<k>.csv (same columns as batch_all.csv).
usage: R=out/palmdale_ca python recheck_batches.py [N=20]"""
import os, sys
import numpy as np, pandas as pd
R = os.environ.get('R', 'out/palmdale_ca'); N = int(sys.argv[1]) if len(sys.argv) > 1 else 20
B = pd.read_csv(R + '/work/batch_all.csv')
for k, ix in enumerate(np.array_split(np.arange(len(B)), N)): B.iloc[ix].to_csv(f'{R}/work/batch2_{k}.csv', index=False)
print(len(B), 'parcels in', N, 'batches')
