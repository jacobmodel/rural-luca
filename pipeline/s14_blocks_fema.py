# Step 14. Add the FEMA residential structures with no address to the block comparison.
#  e_all  = FEMA residential with no address within 30 m, in the block
#  e_conf = those confirmed as a building by a footprint, lidar roof or model building (step 13)
#  e_nofp = confirmed, but not by a footprint
#  gap_nad = nad - luca;  gap_plus = nad + e_conf - luca
# "Excess over LUCA" = sum over blocks of max(gap, 0).
# out: W/det/blocks_luca_fema.csv
import geopandas as gpd, pandas as pd, numpy as np
from rlconfig import load, d, w
C = load()
bk = gpd.read_file(d(C, 'blocks_cmp.gpkg')); print(bk[['luca', 'nad', 'fp40', 'fema_res', 'hu2020']].sum().to_dict(), len(bk))
E = gpd.read_file(w(C, 'det', 'fema_noaddr.gpkg')); s = pd.read_csv(w(C, 'det', 'e_scored.csv')); km = pd.read_csv(w(C, 'det', 'fema_keymap.csv'))
E = E.merge(km, on='key').merge(s[['ekey', 'fp', 'lidar', 'model']], on='ekey'); E['conf'] = E.fp | E.lidar | E.model; E['nofp'] = E.conf & ~E.fp
p = E.copy(); p['geometry'] = E.representative_point(); p = p.to_crs(bk.crs)
j = gpd.sjoin(p, bk[['geometry']].reset_index(), predicate='within'); print('placed', len(j), 'of', len(E))
g = j.groupby('index').agg(e_all=('key', 'size'), e_conf=('conf', 'sum'), e_nofp=('nofp', 'sum'))
b = bk.join(g).fillna({'e_all': 0, 'e_conf': 0, 'e_nofp': 0})
for c in ['e_all', 'e_conf', 'e_nofp']: b[c] = b[c].astype(int)
b['gap_nad'] = b.nad - b.luca; b['gap_plus'] = b.nad + b.e_conf - b.luca
print('NAD over LUCA, summed over blocks where positive:', b.gap_nad.clip(lower=0).sum(), ' blocks', (b.gap_nad > 0).sum())
print('NAD+confirmed FEMA over LUCA:', b.gap_plus.clip(lower=0).sum(), ' blocks', (b.gap_plus > 0).sum())
print('LUCA over NAD (blocks where LUCA higher):', (-b.gap_nad).clip(lower=0).sum(), ' blocks', (b.gap_nad < 0).sum())
c = b[b.e_conf > 0]
print('confirmed FEMA no-addr:', b.e_conf.sum(), 'in', len(c), 'blocks')
print(' in blocks where LUCA > NAD:', c[c.gap_nad < 0].e_conf.sum(), ' LUCA==NAD:', c[c.gap_nad == 0].e_conf.sum(), ' NAD > LUCA:', c[c.gap_nad > 0].e_conf.sum())
absorb = np.minimum(b.e_conf, (-b.gap_nad).clip(lower=0)); print(' absorbable by LUCA surplus:', absorb.sum(), ' not absorbable:', b.e_conf.sum() - absorb.sum())
absorb2 = np.minimum(b.e_nofp, (-b.gap_nad).clip(lower=0)); print(' no-footprint confirmed:', b.e_nofp.sum(), ' beyond LUCA surplus:', b.e_nofp.sum() - absorb2.sum())
print('totals: LUCA', b.luca.sum(), ' NAD', b.nad.sum(), ' NAD+conf', b.nad.sum() + b.e_conf.sum(), ' HU2020', b.hu2020.sum(), ' fema_res', b.fema_res.sum())
b.drop(columns='geometry').to_csv(w(C, 'det', 'blocks_luca_fema.csv'), index=False)
