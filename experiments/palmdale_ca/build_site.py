"""Site data for the Palmdale pilot page: $R/site/{data/*.json, views/*.webp, naip.webp}.
usage: R=out/palmdale_ca python build_site.py"""
import json, os, shutil, sys
import pandas as pd, geopandas as gpd, numpy as np
sys.path.insert(0, os.path.dirname(__file__)); from readcalls import read
R = os.environ.get('R', 'out/palmdale_ca'); S = R + '/site'; os.makedirs(S + '/data', exist_ok=True); os.makedirs(S + '/views', exist_ok=True)
U = 32611
g = pd.read_csv(R + '/work/sample.csv', dtype={'ain': str})
c = read(R + '/work/calls_*.csv'); g = g.merge(c, on='key', how='left')
g['flag'] = ''
multi = g.extra >= 5  # apartment complexes and mobile home parks: their units are likely listed already; verify by hand
g.loc[multi, 'flag'] = 'multi-unit site'; g.loc[multi, 'luca_action'] = 'check'
nonres = (g.gone == 'yes') & g.note.str.contains('non-?residential|school', case=False, na=False)
g.loc[nonres, 'gone'] = 'no'
P = gpd.read_parquet(R + '/data/parcels.parquet').to_crs(U).set_index('AIN')
pt = P.loc[g.ain].geometry.representative_point().to_crs(4326)
g['lat'] = pt.y.round(6).values; g['lon'] = pt.x.round(6).values
g['acres'] = (g.parea / 4046.86).round(2)
X = pd.read_parquet(R + '/work/leads.parquet'); N = X.groupby('lead').ain.nunique().to_dict()
# estimate: weighted extra units on parcels called add, by lived-in tier
a = g[g.luca_action == 'add']
est = {t: float((a[m].extra * a[m].w).sum()) for t, m in [('likely', a.lived_in >= 4), ('possible', a.lived_in == 3)]}
est_raw = {t: int(a[m].extra.sum()) for t, m in [('likely', a.lived_in >= 4), ('possible', a.lived_in == 3)]}
by_lead = {}
for L in ['A', 'B', 'C', 'D']:
    s = g[g.leads.str.contains(L)]
    by_lead[L] = dict(parcels=int(N.get(L, 0)), checked=int(len(s)), add=int((s.luca_action == 'add').sum()), check=int((s.luca_action == 'check').sum()),
                      likely=int(s[(s.luca_action == 'add') & (s.lived_in >= 4)].extra.sum()), possible=int(s[(s.luca_action == 'add') & (s.lived_in == 3)].extra.sum()))
types = g[g.luca_action == 'add'].groupby('extra_type').extra.sum().astype(int).to_dict()
juris = {k: dict(likely=float((a[(a.in_city == k) & (a.lived_in >= 4)].extra * a[(a.in_city == k) & (a.lived_in >= 4)].w).sum()),
                 possible=float((a[(a.in_city == k) & (a.lived_in == 3)].extra * a[(a.in_city == k) & (a.lived_in == 3)].w).sum())) for k in [True, False]}
B = gpd.read_parquet(R + '/work/blocks_cmp.parquet')
B['gap'] = B.asr_res - B.luca
tot = B.groupby('in_city')[['luca', 'addr', 'asr_res', 'asr_new']].sum().astype(int)
over = B[B.gap > 0]
st = dict(n_checked=int(len(g)), n_calls=int(g.luca_action.notna().sum()), leads=N, by_lead=by_lead, est=est, est_raw=est_raw, types=types,
          juris={'city': juris[True], 'uninc': juris[False]}, gone=int((g.gone == 'yes').sum()),
          blocks=dict(n=int(len(B)), luca=int(B.luca.sum()), addr=int(B.addr.sum()), asr=int(B.asr_res.sum()), asr_new=int(B.asr_new.sum()),
                      over_blocks=int(len(over)), over_units=int(over.gap.sum()), over_new=int(over.asr_new.sum()),
                      under_blocks=int((B.gap < 0).sum()), under_units=int(-B.gap[B.gap < 0].sum()),
                      city=tot.loc[True].to_dict(), uninc=tot.loc[False].to_dict()),
          lidar_new=int(len(gpd.read_parquet(R + '/work/lidar_new.parquet'))))
json.dump(st, open(S + '/data/stats.json', 'w'), indent=1)
cols = ['key', 'lat', 'lon', 'leads', 'in_city', 'UseDescription', 'addr_n', 'asr_units', 'house_n', 'lidar_new', 'adu_permits', 'new_permits', 'acres', 'w',
        'dwellings', 'known', 'extra', 'extra_type', 'lived_in', 'luca_action', 'gone', 'confidence', 'note', 'flag']
rows = g[cols].rename(columns={'UseDescription': 'use'}).replace({np.nan: None}).to_dict('records')
json.dump(rows, open(S + '/data/parcels.json', 'w'), separators=(',', ':'))
Bg = B.to_crs(4326); Bg['geometry'] = Bg.geometry.simplify(0.00008)
Bg[['GEOID20', 'luca', 'addr', 'asr_res', 'asr_new', 'gap', 'in_city', 'geometry']].rename(columns={'GEOID20': 'id'}).to_file(S + '/data/blocks.json', driver='GeoJSON', COORDINATE_PRECISION=5)
ar = gpd.read_file(R + '/data/pd_area.geojson'); pl = gpd.read_file(f'zip://{R}/dl/place06.zip'); city = pl[pl.NAME == 'Palmdale'].to_crs(4326)
gpd.GeoDataFrame({'name': ['pilot area', 'Palmdale city']}, geometry=[ar.geometry.iloc[0].simplify(0.0003), city.geometry.iloc[0].simplify(0.0003)], crs=4326).to_file(S + '/data/outline.json', driver='GeoJSON', COORDINATE_PRECISION=5)
keep = set(g[g.luca_action.isin(['add', 'check']) | (g.gone == 'yes')].key)
for f in os.listdir(S + '/views'):
    if f[:-5] not in keep: os.remove(S + '/views/' + f)
for k in keep:
    if not os.path.exists(f'{S}/views/{k}.webp'): shutil.copy(f'{R}/work/views/{k}.webp', f'{S}/views/{k}.webp')
if os.path.exists(R + '/site_naip.webp'): shutil.copy(R + '/site_naip.webp', S + '/naip.webp'); shutil.copy(R + '/site_naip.json', S + '/data/naip.json')
print(json.dumps(st, indent=1)[:1500]); print('views', len(keep))
