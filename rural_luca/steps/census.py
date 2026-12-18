"""Census inputs: the LUCA address block count file for the county and the state's 2020 TIGER/Line blocks
(tabblock20: HOUSING20, POP20), cached once for every county. Joins the LUCA counts onto the county's blocks.
out: D/luca/<LUCA file>.txt, D/blocks.gpkg   (cache: tiger/<state file>.zip)
"""
import os

from ..remote import download


def run(C):
    import geopandas as gpd, pandas as pd
    lf = download(C.census.luca_url, C.d('luca', os.path.basename(C.census.luca_url)))
    tz = download(C.census.tiger_blocks_url, C.cache('tiger', os.path.basename(C.census.tiger_blocks_url)))
    g = gpd.read_file(f'zip://{tz}', where=f"COUNTYFP20='{C.county_fips}'")
    L = pd.read_csv(lf, sep='|', dtype={'BLOCK_GEOID': str})
    g = g.merge(L[['BLOCK_GEOID', 'TOTAL_HOUSING_UNITS', 'TOTAL_GROUP_QUARTERS', 'TOTAL_UNITS']], left_on='GEOID20', right_on='BLOCK_GEOID', how='left')
    print('blocks', len(g), 'luca rows', len(L), 'matched', g.BLOCK_GEOID.notna().sum(), '| 2020 HU', g.HOUSING20.sum())
    print('  luca blocks not in 2020 blocks:', (~L.BLOCK_GEOID.isin(g.GEOID20)).sum())
    g.drop(columns=['BLOCK_GEOID']).to_file(C.d('blocks.gpkg'))
