"""Large footprints in blocks where the Census list is well above the address points, for the apartment check
(prompts/apartments.md): an apartment building is one address point but many Census units.
Blocks: apartments.blocks, or every block with luca - address points >= apartments.min_gap. Footprints: 40 m2+
footprints (bldg_scored2) of apartments.min_m2 or more whose representative point is in one of the blocks.
out: W/aicheck/apartments.gpkg (key w<i>, GEOID20, m2), W/cand_w.csv, chips, panels/<key>.jpg, apartments_batch_<i>.csv,
     PROMPT_apartments.md
"""
from ..checks import render, write_batches

LABEL = 'Large building (ring inside its outline)'


def blocks(C):
    import geopandas as gpd
    bk = gpd.read_file(C.d('blocks_cmp.gpkg'))
    if C.apartments.blocks: return bk[bk.GEOID20.isin(C.apartments.blocks)]
    return bk[bk.luca - bk.nad >= C.apartments.min_gap]


def footprints(C):
    import geopandas as gpd
    B = gpd.read_file(C.w('bldg_scored2.gpkg')); B = B[B['area'] >= C.apartments.min_m2]
    bk = blocks(C)[['GEOID20', 'geometry']].to_crs(B.crs)
    j = gpd.sjoin(B[['geometry']].assign(geometry=B.representative_point()), bk, predicate='within')
    j = j[~j.index.duplicated()].sort_index()
    F = B.loc[j.index, ['geometry']].to_crs(C.proj_crs)
    F.insert(0, 'm2', F.area / C.FT ** 2); F.insert(0, 'GEOID20', j.GEOID20.values); F.insert(0, 'key', [f'w{i}' for i in range(len(F))])
    return F.reset_index(drop=True)


def run(C):
    import pandas as pd
    from . import chips
    from .review import draw
    F = footprints(C); F.to_file(C.w('aicheck', 'apartments.gpkg')); print('footprints', len(F), 'in', F.GEOID20.nunique(), 'blocks')
    c = F.geometry.representative_point()
    cand = pd.DataFrame(dict(key=F.key, x=c.x, y=c.y)); cand.to_csv(C.w('cand_w.csv'), index=False)
    chips.spots(C, cand)
    K = pd.DataFrame(dict(key=F.key, label=LABEL))
    draw(C, K, C.w('aicheck', 'panels'), extra=('cand_w.csv',))
    write_batches(C, K, C.review.batches.apartments, 'apartments_batch')
    render(C, "apartments", "apartments", batches=C.review.batches.apartments, min_m2=C.apartments.min_m2)
