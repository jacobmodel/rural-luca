"""Fold the pinpoint calls (work/pins_*.csv) into vec.json (overlay data) and add candidate lat/lon to parcels.json.
usage: R=out/palmdale_ca python merge_pins.py"""
import json, os, sys, glob, re
import pandas as pd, geopandas as gpd
from pyproj import Transformer
sys.path.insert(0, os.path.dirname(__file__)); from readcalls import read
R = os.environ.get('R', 'out/palmdale_ca'); U = 32611; PX = 1024
C = json.load(open(R + '/work/cands.json')); PJ = R + '/site/data/parcels.json'; PS = json.load(open(PJ))
pins = pd.concat([pd.read_csv(f, dtype=str, keep_default_na=False) for f in sorted(glob.glob(R + '/work/pins_*.csv'))]).drop_duplicates('key').set_index('key')
smp = pd.read_csv(R + '/work/sample.csv', dtype={'ain': str}).set_index('key')
P = gpd.read_parquet(R + '/data/parcels.parquet').to_crs(U).set_index('AIN')
tl = Transformer.from_crs(U, 4326, always_xy=True)
st = dict(ai_yes=0, ai_no=0, ai_unsure=0, moved=0, pins=0, rule_kept=0)
for p in PS:
    k = p['key']
    if k not in C: continue
    v = C[k]
    # one source per permit: drop state-report county rows when EPIC-LA has the case
    if any(x['src'].startswith('LA County (EPIC') for x in v['pm']): v['pm'] = [x for x in v['pm'] if x['src'] != 'LA County']
    if k in pins.index:
        r = pins.loc[k]; seen = r.seen.strip().lower()
        ids = {int(x) for x in re.findall(r'\d+', r.ids)} & {b['id'] for b in v['b']}
        pl = [[int(float(a)), int(float(b))] for a, b in re.findall(r'(-?[\d.]+)\s+(-?[\d.]+)', r.pins)]
        pl = [q for q in pl if 0 <= q[0] < PX and 0 <= q[1] < PX]
        v['ai'] = dict(seen=seen, label=r.label.strip(), conf=r.confidence.strip(), why=r.why.strip())
        st['ai_' + seen] = st.get('ai_' + seen, 0) + 1
        if seen in ('yes', 'unsure') and (ids or pl):
            before = {b['id'] for b in v['b'] if b['c']}
            for b in v['b']: b['c'] = int(b['id'] in ids)
            v['pin'] = pl; st['pins'] += len(pl); st['moved'] += before != ids
        else: st['rule_kept'] += 1
    # candidate position: centroid of marked buildings and pins, in lat/lon
    g = P.loc[[smp.loc[k, 'ain']]].geometry.iloc[0]; x0, y0, x1, y1 = g.bounds
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2; h = max(min(max(x1 - x0, y1 - y0) / 2 + 15, 160), 45); s = 2 * h / PX
    pts = [(sum(b['r'][0::2]) / len(b['r'][0::2]), sum(b['r'][1::2]) / len(b['r'][1::2])) for b in v['b'] if b['c']] + [tuple(q) for q in v.get('pin', [])]
    if pts:
        ux = cx - h + sum(q[0] for q in pts) / len(pts) * s; uy = cy + h - sum(q[1] for q in pts) / len(pts) * s
        lon, lat = tl.transform(ux, uy); p['clat'], p['clon'] = round(lat, 6), round(lon, 6)
    if k in pins.index: p['pin_seen'] = v['ai']['seen']
json.dump(C, open(R + '/site/data/vec.json', 'w'), separators=(',', ':'))
json.dump(PS, open(PJ, 'w'), separators=(',', ':'))
print(st, os.path.getsize(R + '/site/data/vec.json'))
