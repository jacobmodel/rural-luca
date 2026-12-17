# Score the pilot runs: hit rates on labeled addresses, footprint controls and empty-ground controls.
import os, sys, glob, pandas as pd, geopandas as gpd, warnings
warnings.filterwarnings('ignore')
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from rlconfig import load, w
C = load()
lab = pd.read_csv(w(C, 'det', 'labeled.csv')); fp = gpd.read_file(w(C, 'det', 'ctrl_fp.gpkg')); bg = pd.read_csv(w(C, 'det', 'ctrl_bg.csv'))
rows = []
for f in sorted(glob.glob(w(C, 'det', 'pilot_*.gpkg'))):
    cfg = f.split('pilot_')[1][:-5]; D = gpd.read_file(f)
    for thr in [0.5, 0.7]:
        d = D[(D.score >= thr) & (D.area_m2 >= 20)]
        near = set(d[d.d <= 30].key)
        r = dict(cfg=cfg, thr=thr)
        for c in ['dwelling', 'unclear', 'none']:
            k = lab[lab.call == c].key; r[c] = f'{k.isin(near).sum()}/{len(k)}'
        # footprint recall: detection overlapping >=30% of the footprint
        hits = []
        for b in fp.itertuples():
            dd = d[d.key == b.key]
            hits.append(bool(len(dd)) and bool(dd.intersection(b.geometry).area.max() >= 0.3 * b.geometry.area))
        by = fp.assign(hit=hits); r['fp_recall'] = f'{sum(hits)}/{len(fp)}'
        for lo, hi in [(40, 100), (100, 1e9)]:
            s = by[(by['area'] >= lo) & (by['area'] < hi)]; r[f'fp_{lo}'] = f'{int(s.hit.sum())}/{len(s)}'
        r['bg_false'] = f'{bg.key.isin(near).sum()}/{len(bg)}'
        rows.append(r)
print(pd.DataFrame(rows).to_string(index=False))
