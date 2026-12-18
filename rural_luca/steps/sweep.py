"""Search for homes nothing else saw (optional): run the building model on the kept sweep tiles (all of them, or a
random sample of sweep.sample with sweep.seed, kept in W/sweep/sample.csv), keep detections with score >= 0.5 and
20 m2+, merge any that touch, and keep the ones with no E911 point, footprint, FEMA structure, lidar roof or
existing candidate within 30 m. Those go on contact sheets for a visual check.
in:  W/sweep/tiles.parquet (step buildable); the model weights (step detect)
out: W/sweep/sample.csv (key T<i>_<j>, x, y in proj_crs), det.gpkg, new.gpkg, sheet_<n>.jpg, sheet_index.csv, summary.json
     (plus sweep.facts from the config: findings of the visual check, filled in by hand)
"""
import json, os

R = 30      # known within 30 m


def known(C, D):
    """Name of the first known source within 30 m of each detection ('' if none)."""
    import geopandas as gpd, pandas as pd
    from ..geo import gdf_wkb
    P = C.proj_crs; cc = pd.read_csv(C.site_dir('data', 'candidates.csv'))
    K = {'E911 point': gdf_wkb(pd.read_parquet(C.d('addresses.parquet'), columns=['geometry'])),
         'footprint': gdf_wkb(pd.read_parquet(C.d('buildings.parquet'), columns=['geometry'])),
         'FEMA structure': gpd.read_parquet(C.d('fema.parquet')),
         'lidar roof': gpd.read_file(C.d('lidar_roofs.gpkg')),
         'existing candidate': gpd.GeoDataFrame(geometry=gpd.points_from_xy(cc.lon_wgs84, cc.lat_wgs84), crs=4326)}
    out = pd.Series('', index=D.index)
    for nm, g in K.items():
        j = gpd.sjoin_nearest(D[['geometry']], g[['geometry']].to_crs(P), max_distance=R * C.FT)
        out[D.index.isin(j.index) & (out == '')] = nm
    return out


def adds_kept(C):
    """Percent of the likely new units (possible adds tagged add and lived in 4-5) that fall in a kept tile."""
    import geopandas as gpd, pandas as pd
    cc = pd.read_csv(C.site_dir('data', 'candidates.csv'))
    if 'tag_lived_in' not in cc: return {}
    a = cc[cc.suggested_action.str.startswith('Possible add') & cc.tag_luca_action.isin(['add', 'add, check location']) & (cc.tag_lived_in >= 4)]
    t = gpd.read_parquet(C.w('sweep', 'tiles.parquet'))
    g = gpd.GeoDataFrame(geometry=gpd.points_from_xy(a.lon_wgs84, a.lat_wgs84), crs=4326).to_crs(t.crs)
    k = gpd.sjoin(g, t[['geometry', 'keep']], predicate='within').keep
    return dict(keep_adds45_pct=round(100 * k.mean(), 1)) if len(k) else {}


def sheets(C, N, out):
    """Contact sheets (16 per sheet, 4 across) of 60 m ortho views with each unknown building outlined."""
    from PIL import ImageDraw
    from ..imagery import ortho_index, ortho_mosaic
    from ..panels import contact_sheet
    OR = ortho_index(C, C.proj_crs); S = 30 * C.FT; PX = 384; ims = []
    for i, r in N.iterrows():
        c = r.geometry.centroid; b = (c.x - S, c.y - S, c.x + S, c.y + S); im = ortho_mosaic(OR, b, PX); d = ImageDraw.Draw(im)
        tr = lambda x, y: ((x - b[0]) / (2 * S) * PX, (b[3] - y) / (2 * S) * PX)
        for p in getattr(r.geometry, 'geoms', [r.geometry]): d.line([tr(*xy) for xy in p.exterior.coords], fill=(255, 0, 220), width=2)
        d.rectangle([0, 0, PX, 18], fill=(0, 0, 0)); d.text((4, 3), f'{i + 1}  {r.area_m2:.0f} m2  score {r.score:.2f}', fill=(255, 255, 255))
        ims.append(im)
    for p in range(0, len(ims), 16): contact_sheet(ims[p:p + 16], f'{out}_{p // 16}.jpg')


def run(C):
    import geopandas as gpd, numpy as np, pandas as pd
    from ..geo import dedupe
    from .detect import Model
    SW = C.sweep; P = C.proj_crs; f = C.w('sweep', 'sample.csv')
    if not os.path.exists(f):
        t = gpd.read_parquet(C.w('sweep', 'tiles.parquet')); k = t[t.keep]
        if SW.sample: k = k.sample(min(SW.sample, len(k)), random_state=SW.seed)
        c = k.geometry.centroid.to_crs(P)
        pd.DataFrame(dict(key=[f'T{i}_{j}' for i, j in zip(k.i, k.j)], x=c.x.values, y=c.y.values)).to_csv(f, index=False)
    pts = pd.read_csv(f); det = C.w('sweep', 'det.gpkg')
    if not os.path.exists(det): Model(C).detect(pts, 'ortho', float(C.model.res_m), det, C.model.threads)
    D = gpd.read_file(det).to_crs(P); n_raw = len(D)
    D = D[(D.score >= 0.5) & (D.area_m2 >= 20)].sort_values('score', ascending=False).reset_index(drop=True)
    D = D.iloc[dedupe(D, min_overlap=0)].copy(); D['known'] = known(C, D)
    N = D[D.known == ''].sort_values('area_m2', ascending=False).reset_index(drop=True)
    N.to_file(C.w('sweep', 'new.gpkg')); print('raw', n_raw, 'model buildings', len(D), 'unknown', len(N))
    print(D.known.replace('', 'unknown').value_counts().to_string())
    if len(N):
        sheets(C, N, C.w('sweep', 'sheet'))
        N[['key', 'score', 'area_m2']].assign(n=np.arange(1, len(N) + 1)).to_csv(C.w('sweep', 'sheet_index.csv'), index=False)
    sc = json.load(open(C.w('sweep', 'screen.json'))) if os.path.exists(C.w('sweep', 'screen.json')) else {}
    facts = {k: v for k, v in SW.get('facts', {}).items() if not k.startswith('_')}
    out = dict(**sc, **adds_kept(C), sample=len(pts), model_bldgs=len(D), known=int((D.known != '').sum()), unknown=len(N), **facts)
    json.dump(out, open(C.w('sweep', 'summary.json'), 'w'), indent=1); print(out)
