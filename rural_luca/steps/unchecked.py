"""A random sample of the address points counted as homes without an AI check (a footprint within 30 m and the
nearest FEMA structure Residential), for the AI checker (prompts/unchecked_sample.md). Step estimate scales the calls
to all of them. The sample is drawn once (seed unchecked.seed) and kept.
out: W/aicheck/unchecked_sample.csv (key u<i>, ad_index, id, GEOID20), W/cand_u.csv, chips, panels/<key>.jpg,
     unchecked_batch_<i>.csv, PROMPT_unchecked_sample.md
"""
import os

from ..checks import render, write_batches
from ..rules import unchecked

LABEL = 'Address point (ring) with a building footprint within 30 m'


def sample(C, A):
    """The sample of unchecked points: key, ad_index, id, GEOID20 (block the point falls in)."""
    import geopandas as gpd, pandas as pd
    U = A[unchecked(A.d_fp, A.fe_kind)]
    S = U.sample(min(C.unchecked.sample, len(U)), random_state=C.unchecked.seed)
    bk = gpd.read_file(C.d('blocks_cmp.gpkg'))[['GEOID20', 'geometry']].to_crs(A.crs)
    g = gpd.sjoin(S[['id', 'geometry']], bk, how='left', predicate='within')
    g = g[~g.index.duplicated()]
    return pd.DataFrame(dict(key=[f'u{i}' for i in range(len(S))], ad_index=S.index, id=S.id.values, GEOID20=g.GEOID20.reindex(S.index).values))


def run(C):
    import geopandas as gpd, pandas as pd
    from . import chips
    from .review import draw
    A = gpd.read_file(C.w('addr_scored2.gpkg')); f = C.w('aicheck', 'unchecked_sample.csv')
    if not os.path.exists(f): sample(C, A).to_csv(f, index=False)
    S = pd.read_csv(f); P = A.to_crs(C.proj_crs).geometry
    cand = pd.DataFrame(dict(key=S.key, x=P.x[S.ad_index].values, y=P.y[S.ad_index].values)); cand.to_csv(C.w('cand_u.csv'), index=False)
    chips.spots(C, cand)
    K = pd.DataFrame(dict(key=S.key, label=LABEL))
    draw(C, K, C.w('aicheck', 'panels'), extra=('cand_u.csv',))
    write_batches(C, K, C.review.batches.unchecked, 'unchecked_batch')
    render(C, 'unchecked_sample', 'unchecked_sample', batches=C.review.batches.unchecked, n=len(K))
