"""Add the FEMA residential structures with no address to the block comparison.
 e_all = queue e structures in the block; e_conf = those confirmed by a footprint, lidar roof or model building;
 e_nofp = confirmed, but not by a footprint; gap_nad = nad - luca; gap_plus = nad + e_conf - luca.
out: W/det/blocks_luca_fema.csv
"""
from ..rules import fema_confirmed


def run(C):
    import geopandas as gpd, pandas as pd
    bk = gpd.read_file(C.d('blocks_cmp.gpkg'))
    E = gpd.read_file(C.w('det', 'fema_noaddr.gpkg')).merge(pd.read_csv(C.w('det', 'fema_keymap.csv')), on='key')
    E = E.merge(pd.read_csv(C.w('det', 'e_scored.csv'))[['ekey', 'fp', 'lidar', 'model']], on='ekey')
    E['conf'] = fema_confirmed(E.fp, E.lidar, E.model); E['nofp'] = E.conf & ~E.fp
    p = E.copy(); p['geometry'] = E.representative_point(); p = p.to_crs(bk.crs)
    j = gpd.sjoin(p, bk[['geometry']].reset_index(), predicate='within'); print('placed', len(j), 'of', len(E))
    g = j.groupby('index').agg(e_all=('key', 'size'), e_conf=('conf', 'sum'), e_nofp=('nofp', 'sum'))
    b = bk.join(g).fillna({'e_all': 0, 'e_conf': 0, 'e_nofp': 0})
    for c in ['e_all', 'e_conf', 'e_nofp']: b[c] = b[c].astype(int)
    b['gap_nad'] = b.nad - b.luca; b['gap_plus'] = b.nad + b.e_conf - b.luca
    print('totals: LUCA', b.luca.sum(), ' NAD', b.nad.sum(), ' NAD+conf', b.nad.sum() + b.e_conf.sum(), ' HU2020', b.hu2020.sum(), ' fema_res', b.fema_res.sum())
    print('NAD over LUCA, summed over blocks where positive:', b.gap_nad.clip(lower=0).sum(), ' net:', b.gap_nad.sum())
    b.drop(columns='geometry').to_csv(C.w('det', 'blocks_luca_fema.csv'), index=False)
