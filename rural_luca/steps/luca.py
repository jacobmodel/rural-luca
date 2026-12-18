"""Compare the LUCA block counts with 2020 Census housing units, address points (NAD via Overture), footprints 40 m2+
and FEMA residential structures, block by block.
out: D/blocks_cmp.gpkg, D/luca_cmp.json
"""
import json, os

import numpy as np

from ..geo import gdf_wkb
from ..rules import MIN_AREA, RESIDENTIAL


def read_luca(f):
    """(housing units by 15-digit block GEOID, county total, units not yet placed in a block) from a LUCA count file."""
    import pandas as pd
    L = pd.read_csv(f, sep='|', dtype=str); tot = L[L.BLOCK_GEOID == 'TOTAL'].iloc[0]; ung = L[L.BLOCK_GEOID == 'UNGEOCODED']
    L = L[L.TRACT.notna() & (L.TRACT != '')].copy(); L['geoid'] = L.BLOCK_GEOID.str[:15]; L['luca'] = L.TOTAL_HOUSING_UNITS.astype(int)
    return L.groupby('geoid').luca.sum(), int(tot.TOTAL_HOUSING_UNITS), int(ung.TOTAL_HOUSING_UNITS.astype(int).sum())


def count(blocks, pts, name):
    """Number of points within each block, as a new column."""
    import geopandas as gpd
    j = gpd.sjoin(gpd.GeoDataFrame(geometry=pts.geometry.values, crs=pts.crs).to_crs(blocks.crs), blocks[['GEOID20', 'geometry']], predicate='within')
    blocks[name] = j.groupby('GEOID20').size().reindex(blocks.GEOID20).fillna(0).astype(int).values


def run(C):
    import geopandas as gpd, pandas as pd
    M = C.metric_crs
    cent = lambda g: gpd.GeoDataFrame(geometry=g.to_crs(M).centroid, crs=M)
    K = gpd.read_file(C.d('blocks.gpkg')); lu, tot, ung = read_luca(C.d('luca', os.path.basename(C.census.luca_url)))
    K['luca'] = K.GEOID20.map(lu).fillna(0).astype(int); K['hu2020'] = K.HOUSING20
    count(K, gdf_wkb(pd.read_parquet(C.d('addresses.parquet'), columns=['geometry'])), 'nad')
    KB = gdf_wkb(pd.read_parquet(C.d('buildings.parquet'), columns=['geometry']))
    count(K, cent(KB[KB.to_crs(M).area >= MIN_AREA]), 'fp40')
    F = gpd.read_parquet(C.d('fema.parquet')); count(K, cent(F[F.OCC_CLS == RESIDENTIAL]), 'fema_res')
    kc = ['hu2020', 'luca', 'nad', 'fp40', 'fema_res']
    tk = K.groupby('TRACTCE20')[kc].sum(); tk.loc['Total'] = tk.sum(); print(C.title, '\n', tk.to_string())
    corr = lambda a, b: round(float(np.corrcoef(K[a], K[b])[0, 1]), 3)
    out = dict(county_total=tot, ungeocoded=ung, tracts=tk.reset_index().to_dict('records'),
               corr={f'{x}~luca': corr(x, 'luca') for x in ['hu2020', 'nad', 'fp40', 'fema_res']},
               nad_gt_luca=dict(blocks=int((K.nad > K.luca).sum()), extra=int((K.nad - K.luca).clip(0).sum())),
               fp_gt_luca=dict(blocks=int((K.fp40 > K.luca + 2).sum()), extra=int((K.fp40 - K.luca).clip(0).sum())),
               luca0_nad=int(K.nad[K.luca == 0].sum()), luca0_fp=int(K.fp40[K.luca == 0].sum()))
    K.to_crs(4326).to_file(C.d('blocks_cmp.gpkg'))
    json.dump({C.name: out}, open(C.d('luca_cmp.json'), 'w'), indent=1, default=int)
