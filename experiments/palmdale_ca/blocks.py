"""Census blocks in the pilot area (representative point inside) with the LUCA list count and county records.
luca: Census LUCA housing units. addr: county address points. asr / asr_res: Assessor units on all / residential
parcels; asr_new: residential units built 2020 or later. house: FEMA residential structures 60 m2+ on a 2020 outline.
Needs $R/dl/blocks.zip (TIGER 2020 blocks, LA County), $R/dl/luca.txt (LUCA block counts, LA County) and parcels.py.
Writes $R/work/blocks_cmp.parquet and .csv.
usage: R=out/palmdale_ca python blocks.py"""
import os
import pandas as pd, geopandas as gpd
R = os.environ.get('R', 'out/palmdale_ca'); U = 32611
area = gpd.read_file(R + '/data/pd_area.geojson').to_crs(U).geometry.iloc[0]
pl = gpd.read_file(f'zip://{R}/dl/place06.zip').to_crs(U); city = pl[pl.NAME == 'Palmdale'].geometry.iloc[0]
B = gpd.read_file(f'zip://{R}/dl/blocks.zip').to_crs(U)
B = B[B.representative_point().within(area)][['GEOID20', 'geometry']].reset_index(drop=True)
L = pd.read_csv(R + '/dl/luca.txt', sep='|', dtype=str); L = L[L.BLOCK_GEOID.str.len() == 15].set_index('BLOCK_GEOID')
B['luca'] = pd.to_numeric(L.TOTAL_HOUSING_UNITS).reindex(B.GEOID20).fillna(0).values
B['in_city'] = B.representative_point().within(city)

def per_block(g, w=None):
    """Count (or sum column w) of features by the block holding their representative point."""
    g = g.assign(geometry=g.representative_point())
    j = gpd.sjoin(g, B[['GEOID20', 'geometry']], predicate='within')
    s = j.groupby('GEOID20').size() if w is None else j.groupby('GEOID20')[w].sum()
    return s.reindex(B.GEOID20).fillna(0).astype(float).values

B['addr'] = per_block(gpd.read_parquet(R + '/work/cams_p.parquet').to_crs(U))
pa = gpd.read_parquet(R + '/data/parcels.parquet').to_crs(U)
pa['u'] = pa[[f'Units{i}' for i in range(1, 6)]].fillna(0).sum(axis=1)
res = pa.UseType.eq('Residential')
B['asr'] = per_block(pa, 'u')
f = gpd.read_parquet(R + '/work/fema_p.parquet'); o = gpd.read_parquet(R + '/work/outlines_p.parquet')
hl = f[f.res & (f.SQMETERS >= 60)]; hl = hl[hl.index.isin(gpd.sjoin(hl, o[['geometry']], predicate='intersects').index)]
B['house'] = per_block(hl)
B['asr_res'] = per_block(pa[res], 'u')
B['asr_new'] = per_block(pa[res & (pd.to_numeric(pa.YearBuilt1, errors='coerce') >= 2020)], 'u')
B.to_parquet(R + '/work/blocks_cmp.parquet')
B.drop(columns='geometry').to_csv(R + '/work/blocks_cmp.csv', index=False)
print(len(B), 'blocks', B[['luca', 'addr', 'asr', 'house', 'asr_res', 'asr_new']].sum().to_dict())
