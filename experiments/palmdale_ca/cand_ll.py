"""vec.json for the page (shown units) and candidate lat/lon on parcels.json, from cands_shown.json.
Candidate lat/lon is the centre of the marked buildings and pins, used by the map dots and fly-to.
usage: R=out/palmdale_ca python cand_ll.py"""
import json, os
import pandas as pd, geopandas as gpd
from pyproj import Transformer
R = os.environ.get('R', 'out/palmdale_ca'); U = 32611; PX = 1024
C = json.load(open(R + '/work/cands_shown.json')); PJ = R + '/site/data/parcels.json'; PS = json.load(open(PJ))
smp = pd.read_csv(R + '/work/sample.csv', dtype={'ain': str}).set_index('key')
P = gpd.read_parquet(R + '/data/parcels.parquet').to_crs(U).set_index('AIN'); tl = Transformer.from_crs(U, 4326, always_xy=True)
for p in PS:
    v = C.get(p['key'])
    if not v: continue
    g = P.loc[[smp.loc[p['key'], 'ain']]].geometry.iloc[0]; x0, y0, x1, y1 = g.bounds
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2; h = max(min(max(x1 - x0, y1 - y0) / 2 + 15, 160), 45); s = 2 * h / PX
    pts = [(sum(b['r'][0::2]) / len(b['r'][0::2]), sum(b['r'][1::2]) / len(b['r'][1::2])) for b in v['b'] if b['c']] + [tuple(q) for q in v.get('pin', [])]
    if pts and p['luca_action'] != 'no action':
        lon, lat = tl.transform(cx - h + sum(q[0] for q in pts) / len(pts) * s, cy + h - sum(q[1] for q in pts) / len(pts) * s)
        p['clat'], p['clon'] = round(lat, 6), round(lon, 6)
json.dump(C, open(R + '/site/data/vec.json', 'w'), separators=(',', ':')); json.dump(PS, open(PJ, 'w'), separators=(',', ':'))
print('vec', len(C), 'with cand ll', sum('clat' in p for p in PS))
