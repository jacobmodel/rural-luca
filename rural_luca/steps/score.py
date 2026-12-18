"""Score address points against footprints and FEMA, and footprints (40 m2+) against addresses. Distances in metres in
metric_crs, nearest-neighbour search up to 200 m (NaN = nothing within 200 m).
out: D/addr_scored.gpkg (address points in the county: d_fp, d_fe, in_zone, fe_kind)
     D/bldg40_scored.gpkg (footprints 40 m2+ touching the county: src, area, d_addr, fe)
"""
from ..geo import gdf_wkb, nearest
from ..rules import R, MIN_AREA, queue_a, queue_b, RESIDENTIAL


def run(C):
    import geopandas as gpd, pandas as pd
    M = C.metric_crs
    z = gpd.read_file(C.d('zone.gpkg')).to_crs(M).union_all()
    m = gpd.read_file(C.d('county.gpkg')).to_crs(M).union_all()
    A = gdf_wkb(pd.read_parquet(C.d('addresses.parquet')), columns=['id', 'number', 'street', 'unit']).to_crs(M)
    A = A[A.within(m)].reset_index(drop=True)
    B = gdf_wkb(pd.read_parquet(C.d('buildings.parquet')), columns=['id', 'sources', 'subtype', 'class']).to_crs(M)
    B = B[B.intersects(m)].reset_index(drop=True)
    B['src'] = B.sources.apply(lambda s: s[0]['dataset'] if s is not None and len(s) else None); B['area'] = B.area
    print('buildings', len(B), B.src.value_counts().to_dict())
    F = gpd.read_parquet(C.d('fema.parquet')).to_crs(M); F['res'] = F.OCC_CLS == RESIDENTIAL
    A['d_fp'] = nearest(A, B, 200); A['d_fe'] = nearest(A, F, 200); A['in_zone'] = A.within(z)
    A['fe_kind'] = gpd.sjoin_nearest(A[['geometry']], F[['geometry', 'PRIM_OCC', 'OCC_CLS']], how='left', max_distance=R).groupby(level=0).OCC_CLS.first()
    print('addresses', len(A), 'no footprint within 30 m:', int(queue_a(A.d_fp).sum()), ' of which FEMA within 30:', int((queue_a(A.d_fp) & (A.d_fe <= R)).sum()))
    B40 = B[B.area >= MIN_AREA].copy(); B40['d_addr'] = nearest(B40, A, 200)
    B40['fe'] = gpd.sjoin(B40[['geometry']], gpd.GeoDataFrame(F[['res']], geometry=F.buffer(2), crs=M), predicate='intersects').groupby(level=0).res.max().reindex(B40.index)
    print('buildings>=40', len(B40), 'no address within 30 m:', int(queue_b(B40.d_addr).sum()))
    A.to_file(C.d('addr_scored.gpkg')); B40.drop(columns=['sources']).to_file(C.d('bldg40_scored.gpkg'))
