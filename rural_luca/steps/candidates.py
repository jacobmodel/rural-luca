"""Review queues (rules in rural_luca/rules.py). Keys are the queue letter plus the row index in the scored layer:
 a (D/addr_scored.gpkg), b (D/bldg40_scored.gpkg, representative point), e (FEMA, numbered e1..eN with a key map to
 BUILD_ID), p (W/addr_scored2.gpkg). Queue l is written by step merge, queue m by step model.
cand_ab.csv holds the a/b spots with a distance over 30 m, cand_a2.csv those with nothing within the 200 m search
radius (the pilot built them in that order; together they are every spot with no match within 30 m).
Also writes the model targets (the a spots, keyed by address id) and the queue e polygons. Coordinates in proj_crs.
out: W/cand_ab.csv, W/cand_a2.csv, W/cand_e.csv, W/cand_p.csv, W/det/targets.csv, W/det/fema_noaddr.csv,
     W/det/fema_noaddr.gpkg, W/det/fema_keymap.csv
"""
import os

from ..rules import R, RESIDENTIAL, queue_a, queue_p


def xy_frame(keys, g):
    import pandas as pd
    return pd.DataFrame(dict(key=keys, x=g.geometry.x, y=g.geometry.y))


def run(C):
    import geopandas as gpd, pandas as pd
    P, FT = C.proj_crs, C.FT; os.makedirs(C.w('det'), exist_ok=True)
    a = gpd.read_file(C.d('addr_scored.gpkg')).to_crs(P); b = gpd.read_file(C.d('bldg40_scored.gpkg'))
    pt = lambda g: g.assign(geometry=g.representative_point()).to_crs(P)
    A, bb = a[a.d_fp > R], pt(b[b.d_addr > R])
    out = pd.concat([xy_frame(['a' + str(i) for i in A.index], A), xy_frame(['b' + str(i) for i in bb.index], bb)])
    out.to_csv(C.w('cand_ab.csv'), index=False); print('cand_ab', len(out))
    A2, b2 = a[a.d_fp.isna()], pt(b[b.d_addr.isna()])
    out = pd.concat([xy_frame(['a' + str(i) for i in A2.index], A2), xy_frame(['b' + str(i) for i in b2.index], b2)])
    out.to_csv(C.w('cand_a2.csv'), index=False); print('cand_a2', len(out))
    # model targets: addresses with no footprint within 30 m
    A = gpd.read_file(C.w('addr_scored2.gpkg')).to_crs(P)
    t = A[queue_a(A.d_fp)]
    xy_frame(('t' + t.id.astype(str)).values, t).to_csv(C.w('det', 'targets.csv'), index=False); print('targets', len(t))
    # queue e: FEMA residential in the county with no address point within 30 m
    F = gpd.read_parquet(C.d('fema.parquet')).to_crs(P); Z = gpd.read_file(C.d('county.gpkg')).to_crs(P).union_all()
    F = F[F.intersects(Z) & (F.OCC_CLS == RESIDENTIAL)].copy()
    j = gpd.sjoin_nearest(F[['geometry']], A[['geometry']], max_distance=R * FT)
    n = F[~F.index.isin(j.index)].copy(); p = n.representative_point(); n['key'] = 'e' + n.BUILD_ID.astype(str); n['x'] = p.x; n['y'] = p.y
    n[['key', 'x', 'y']].to_csv(C.w('det', 'fema_noaddr.csv'), index=False)
    n[['key', 'BUILD_ID', 'SQMETERS', 'VAL_METHOD', 'IMAGE_DATE', 'geometry']].to_file(C.w('det', 'fema_noaddr.gpkg')); print('fema no address', len(n))
    f = pd.read_csv(C.w('det', 'fema_noaddr.csv')); f['ekey'] = ['e%d' % (i + 1) for i in range(len(f))]
    f[['key', 'ekey']].to_csv(C.w('det', 'fema_keymap.csv'), index=False)
    f[['ekey', 'x', 'y']].rename(columns={'ekey': 'key'}).to_csv(C.w('cand_e.csv'), index=False)
    # queue p: addressed footprints next to a non-residential, unclassified or no FEMA structure
    q = A[queue_p(A.d_fp, A.fe_kind)]
    pd.DataFrame(dict(key=['p%d' % i for i in q.index], x=q.geometry.x, y=q.geometry.y, fe_kind=q.fe_kind.fillna('none').values)).to_csv(C.w('cand_p.csv'), index=False)
    print('cand_p', len(q), q.fe_kind.fillna('none').value_counts().to_dict())
