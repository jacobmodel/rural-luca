# Step 3. Census inputs: the LUCA address block count file for the county and 2020 TIGER/Line blocks
# (tabblock20, which carry HOUSING20 and POP20). Joins the LUCA counts onto the blocks.
# out: D/luca/<LUCA file>.txt, D/blocks.gpkg
import os, urllib.request, geopandas as gpd, pandas as pd
from rlconfig import load, d
C = load(); os.makedirs(d(C, 'luca'), exist_ok=True); os.makedirs(d(C, 'tiger'), exist_ok=True)
lf = d(C, 'luca', os.path.basename(C.census.luca_url))
if not os.path.exists(lf): urllib.request.urlretrieve(C.census.luca_url, lf)
tz = d(C, 'tiger', os.path.basename(C.census.tiger_blocks_url))
if not os.path.exists(tz): urllib.request.urlretrieve(C.census.tiger_blocks_url, tz)
g = gpd.read_file(f'zip://{tz}', where=f"COUNTYFP20='{C.county_fips}'")
L = pd.read_csv(lf, sep='|', dtype={'BLOCK_GEOID': str})
g = g.merge(L[['BLOCK_GEOID', 'TOTAL_HOUSING_UNITS', 'TOTAL_GROUP_QUARTERS', 'TOTAL_UNITS']], left_on='GEOID20', right_on='BLOCK_GEOID', how='left')
print('blocks', len(g), 'luca rows', len(L), 'matched', g.BLOCK_GEOID.notna().sum(), '| 2020 HU', g.HOUSING20.sum())
print('  luca blocks not in 2020 blocks:', (~L.BLOCK_GEOID.isin(g.GEOID20)).sum())
g.drop(columns=['BLOCK_GEOID']).to_file(d(C, 'blocks.gpkg'))
