# Step 6. Score address points against footprints and FEMA, and footprints (40 m2+) against addresses.
# Distances in metres in metric_crs; nearest-neighbour search up to 200 m (NaN = nothing within 200 m).
# out: D/addr_scored.gpkg (address points in the county: d_fp, d_fe, in_zone, fe_kind)
#      D/bldg40_scored.gpkg (footprints 40 m2+ touching the county: src, area, d_addr, fe)
import pandas as pd, geopandas as gpd, shapely
from rlconfig import load, d
C = load(); M = C.metric_crs
R = 30
z = gpd.read_file(d(C, 'zone.gpkg')).to_crs(M).union_all()
m = gpd.read_file(d(C, 'county.gpkg')).to_crs(M).union_all()
a = pd.read_parquet(d(C, 'addresses.parquet')); A = gpd.GeoDataFrame(a[['id', 'number', 'street', 'unit']], geometry=shapely.from_wkb(a.geometry), crs=4326).to_crs(M); A = A[A.within(m)].reset_index(drop=True)
kb = pd.read_parquet(d(C, 'buildings.parquet')); B = gpd.GeoDataFrame(kb[['id', 'sources', 'subtype', 'class']], geometry=shapely.from_wkb(kb.geometry), crs=4326).to_crs(M); B = B[B.intersects(m)].reset_index(drop=True)
B['src'] = B.sources.apply(lambda s: s[0]['dataset'] if s is not None and len(s) else None); B['area'] = B.area
print('buildings', len(B), B.src.value_counts().to_dict())
F = gpd.read_file(d(C, 'fema.geojson')).to_crs(M); F['res'] = F.OCC_CLS == 'Residential'
def near(src, tgt, r=R):
    j = gpd.sjoin_nearest(src[['geometry']], tgt[['geometry']], how='left', max_distance=r, distance_col='d'); return j.groupby(level=0).d.min().reindex(src.index)
A['d_fp'] = near(A, B, 200); A['d_fe'] = near(A, F, 200); A['in_zone'] = A.within(z)
A['fe_kind'] = gpd.sjoin_nearest(A[['geometry']], F[['geometry', 'PRIM_OCC', 'OCC_CLS']], how='left', max_distance=R).groupby(level=0).OCC_CLS.first()
print('addresses', len(A), 'no footprint within 30 m:', int((~(A.d_fp <= R)).sum()), ' of which FEMA within 30:', int(((~(A.d_fp <= R)) & (A.d_fe <= R)).sum()))
B40 = B[B.area >= 40].copy(); B40['d_addr'] = near(B40, A, 200)
B40['fe'] = gpd.sjoin(B40[['geometry']], gpd.GeoDataFrame(F[['res']], geometry=F.buffer(2), crs=M), predicate='intersects').groupby(level=0).res.max().reindex(B40.index)
print('buildings>=40', len(B40), 'no address within 30 m:', int((~(B40.d_addr <= R)).sum()))
A.to_file(d(C, 'addr_scored.gpkg')); B40.drop(columns=['sources']).to_file(d(C, 'bldg40_scored.gpkg'))
