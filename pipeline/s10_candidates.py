# Step 10. Review queues (candidate spots). Keys are the queue letter plus the row index in the scored layer.
#  a: address point with no footprint within 30 m           (from D/addr_scored.gpkg index)
#  b: footprint 40 m2+ with no address point within 30 m     (from D/bldg40_scored.gpkg index; representative point)
#  e: FEMA residential structure in the county with no address point within 30 m (numbered e1..eN; keymap to BUILD_ID)
#  l: written by step 9;  m: address keys where only the model sees a building (step 13 a_model.csv, mo=True)
#  p: address point with a footprint within 30 m whose nearest FEMA structure within 30 m is not Residential, or with
#     no FEMA structure within 30 m (from W/addr_scored2.gpkg index): the points the count would otherwise take as homes
#     without a check
# cand_ab.csv holds a/b spots with a distance >30 m; cand_a2.csv holds those with nothing within the 200 m search
# radius (NaN distance). The pilot built them in that order; together they are every spot with no match within 30 m.
# Also writes W/det/targets.csv (model targets: the a spots, keyed by address id) and W/det/fema_noaddr.*.
# Coordinates in proj_crs.
import pandas as pd, geopandas as gpd
from rlconfig import load, d, w
C = load(); P = C.proj_crs; FT = C.FT
a = gpd.read_file(d(C, 'addr_scored.gpkg')).to_crs(P); b = gpd.read_file(d(C, 'bldg40_scored.gpkg'))
bb = b[b.d_addr > 30].copy(); bb['geometry'] = bb.representative_point(); bb = bb.to_crs(P)
A = a[a.d_fp > 30]
rows = [('a' + str(i), g.x, g.y) for i, g in zip(A.index, A.geometry)] + [('b' + str(i), g.x, g.y) for i, g in zip(bb.index, bb.geometry)]
pd.DataFrame(rows, columns=['key', 'x', 'y']).to_csv(w(C, 'cand_ab.csv'), index=False); print('cand_ab', len(rows))
A2 = a[a.d_fp.isna()]; b2 = b[b.d_addr.isna()].copy(); b2['geometry'] = b2.representative_point(); b2 = b2.to_crs(P)
out = pd.concat([pd.DataFrame(dict(key=['a' + str(i) for i in A2.index], x=A2.geometry.x, y=A2.geometry.y)),
                 pd.DataFrame(dict(key=['b' + str(i) for i in b2.index], x=b2.geometry.x, y=b2.geometry.y))])
out.to_csv(w(C, 'cand_a2.csv'), index=False); print('cand_a2', len(out))
# model targets: addresses with no footprint within 30 m
A = gpd.read_file(w(C, 'addr_scored2.gpkg')).to_crs(P)
t = A[~(A.d_fp <= 30)].copy(); t['key'] = 't' + t.id.astype(str); t['x'] = t.geometry.x; t['y'] = t.geometry.y
t[['key', 'x', 'y']].to_csv(w(C, 'det', 'targets.csv'), index=False); print('targets', len(t))
# queue e: FEMA residential in the county with no address point within 30 m
F = gpd.read_file(d(C, 'fema.geojson')).to_crs(P); Z = gpd.read_file(d(C, 'county.gpkg')).to_crs(P).union_all()
F = F[F.intersects(Z) & (F.OCC_CLS == 'Residential')].copy()
j = gpd.sjoin_nearest(F[['geometry']], A[['geometry']], max_distance=30 * FT); keep = ~F.index.isin(j.index)
n = F[keep].copy(); p = n.representative_point(); n['key'] = 'e' + n.BUILD_ID.astype(str); n['x'] = p.x; n['y'] = p.y
n[['key', 'x', 'y']].to_csv(w(C, 'det', 'fema_noaddr.csv'), index=False)
n[['key', 'BUILD_ID', 'SQMETERS', 'VAL_METHOD', 'IMAGE_DATE', 'geometry']].to_file(w(C, 'det', 'fema_noaddr.gpkg')); print('fema no address', len(n))
f = pd.read_csv(w(C, 'det', 'fema_noaddr.csv')); f['ekey'] = ['e%d' % (i + 1) for i in range(len(f))]
f[['key', 'ekey']].to_csv(w(C, 'det', 'fema_keymap.csv'), index=False)
f[['ekey', 'x', 'y']].rename(columns={'ekey': 'key'}).to_csv(w(C, 'cand_e.csv'), index=False)
# queue p: addressed footprints next to a non-residential, unclassified or no FEMA structure
q = A[(A.d_fp <= 30) & (A.fe_kind != 'Residential')]
pd.DataFrame(dict(key=['p%d' % i for i in q.index], x=q.geometry.x, y=q.geometry.y, fe_kind=q.fe_kind.fillna('none').values)).to_csv(w(C, 'cand_p.csv'), index=False)
print('cand_p', len(q), q.fe_kind.fillna('none').value_counts().to_dict())
