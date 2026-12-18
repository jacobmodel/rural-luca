# Model pilot (optional). Builds the test sets the pilot used to choose the model source and resolution, then runs
# the model on them for four settings (ortho 0.3 / 0.6 / 0.15 m and NAIP 0.6 m).
#  labeled.csv: the 40 hand-reviewed a spots (W/sample.csv + W/review.csv; call = dwelling / likely home / ...)
#  ctrl_fp.*:   80 random footprints 40 m2+ (random_state 7)   ctrl_bg.csv: 60 random county points >100 m from anything
# usage: det_pilot.py [run]     (without "run" only the sets are written)
# out: W/det/labeled.csv, ctrl_fp.csv/.gpkg, ctrl_bg.csv, pilot.csv, pilot_<src>_<res>.gpkg
import os, sys, subprocess, numpy as np, pandas as pd, geopandas as gpd
from shapely.geometry import Point
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(HERE))
from rlconfig import load, d, w
C = load(); P = C.proj_crs; FT = C.FT
A = gpd.read_file(w(C, 'addr_scored2.gpkg')).to_crs(P); B = gpd.read_file(w(C, 'bldg_scored2.gpkg')).to_crs(P)
L = gpd.read_file(d(C, 'lidar_roofs.gpkg')).to_crs(P); F = gpd.read_file(d(C, 'fema.geojson')).to_crs(P)
Z = gpd.read_file(d(C, 'county.gpkg')).to_crs(P).union_all()
s = pd.read_csv(w(C, 'sample.csv')); r = pd.read_csv(w(C, 'review.csv')); s = s.merge(r[['sid', 'call']], on='sid'); s = s[s.kind == 'addr_no_fp']
s['key'] = s.sid; s[['key', 'x', 'y', 'call']].to_csv(w(C, 'det', 'labeled.csv'), index=False); print(s.call.value_counts().to_dict())
rng = np.random.default_rng(7); b = B[B.area >= 40].sample(80, random_state=7).copy(); c = b.geometry.representative_point()
b['key'] = 'f' + b.id.astype(str); b['x'] = c.x; b['y'] = c.y; b[['key', 'x', 'y']].to_csv(w(C, 'det', 'ctrl_fp.csv'), index=False); b[['key', 'area', 'geometry']].to_file(w(C, 'det', 'ctrl_fp.gpkg'))
allg = pd.concat([A.geometry, B.geometry, L.geometry, F.geometry]); sidx = gpd.GeoSeries(allg.values, crs=P).sindex
minx, miny, maxx, maxy = Z.bounds; out = []
while len(out) < 60:
    p = Point(rng.uniform(minx, maxx), rng.uniform(miny, maxy))
    if not Z.contains(p): continue
    if len(sidx.query(p.buffer(100 * FT))) == 0: out.append((f'g{len(out)}', p.x, p.y))
pd.DataFrame(out, columns=['key', 'x', 'y']).to_csv(w(C, 'det', 'ctrl_bg.csv'), index=False)
pl = pd.concat([pd.read_csv(w(C, 'det', 'labeled.csv'))[['key', 'x', 'y']], pd.read_csv(w(C, 'det', 'ctrl_fp.csv')), pd.read_csv(w(C, 'det', 'ctrl_bg.csv'))])
pl.to_csv(w(C, 'det', 'pilot.csv'), index=False)
if len(sys.argv) > 1 and sys.argv[1] == 'run':
    for src, res in [('ortho', '0.3'), ('ortho', '0.6'), ('naip', '0.6'), ('ortho', '0.15')]:
        subprocess.run([sys.executable, os.path.join(os.path.dirname(HERE), 's12_detect.py'), w(C, 'det', 'pilot.csv'), src, res, w(C, 'det', f'pilot_{src}_{res}.gpkg'), '2'], check=True)
