"""Census blocks in the pilot area (representative point inside) with the LUCA list count and county records.
luca: Census LUCA housing units. addr: county address points (residential, current); fire: address points marked destroyed by a fire. asr_res: Assessor living units; asr_new: living units on
parcels whose main building was built 2020 or later. house: house-size structures (parcels.py).
Needs $R/dl/blocks_<fips>.parquet (TIGER 2020 blocks of the county), $R/dl/luca.txt (LUCA block counts of the county) and parcels.py.
Writes $R/work/blocks_cmp.parquet and .csv.
usage: COUNTY=napa python blocks.py"""
import os, sys
import pandas as pd, geopandas as gpd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import p, U, CFG

zones = gpd.read_file(p('data', 'zones.geojson')).to_crs(U)
B = gpd.read_parquet(p('dl', f"blocks_{CFG['fips']}.parquet")).to_crs(U)
B = B[B.GEOID20.str[5:11].isin(set(zones.TRACTCE))][['GEOID20', 'ALAND20', 'geometry']].reset_index(drop=True)
B['zone'] = B.GEOID20.str[5:11].map(dict(zip(zones.TRACTCE, zones.zone)))
L = pd.read_csv(p('dl', 'luca.txt'), sep='|', dtype=str); L = L[L.BLOCK_GEOID.str.len() == 15].set_index('BLOCK_GEOID')
B['luca'] = pd.to_numeric(L.TOTAL_HOUSING_UNITS).reindex(B.GEOID20).fillna(0).values


def per_block(g, w=None):
    g = g.assign(geometry=g.representative_point())
    j = gpd.sjoin(g, B[['GEOID20', 'geometry']], predicate='within')
    s = j.groupby('GEOID20').size() if w is None else j.groupby('GEOID20')[w].sum()
    return s.reindex(B.GEOID20).fillna(0).astype(float).values


P = gpd.read_parquet(p('work', 'parcels_t.parquet'))
C = gpd.read_parquet(p('work', 'cams_p.parquet')); B['addr'] = per_block(C[C.known])
# address points marked destroyed by a fire (Napa): homes the Census list may still hold
B['fire'] = per_block(C[C.fire]) if 'fire' in C else 0.0
B['asr_res'] = per_block(P, 'asr_units')
B['asr_new'] = per_block(P[P.year_built >= 2020], 'asr_units')
B['house'] = per_block(P, 'house_n')
B.to_parquet(p('work', 'blocks_cmp.parquet')); B.drop(columns='geometry').to_csv(p('work', 'blocks_cmp.csv'), index=False)
print(len(B), 'blocks', B[['luca', 'addr', 'fire', 'asr_res', 'asr_new', 'house']].sum().to_dict())
print(B.groupby('zone')[['luca', 'addr', 'asr_res']].sum())
