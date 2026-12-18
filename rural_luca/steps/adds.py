"""Sharper views of the possible adds, for the occupancy check (step rank) and the LUCA tagger (step tags).
The possible adds (structures called home or likely home with no address point within 30 m) are re-cut at 768 px for
60 m with area-average resampling, near the photos' native detail; a spot whose views differ from its 256-px chip is
cut again once.
in:  site/data/candidates.csv (step exports)
out: W/aicheck/adds_keys.csv, W/chips_hr/, W/aicheck/adds_panels/<key>.jpg (4x2 panels), site/hires/<key>.webp
     (strips for the site's zoom box), adds_batch_<i>.csv (occupancy check), tags_batch_<i>.csv (LUCA tagger:
     key, how_found, size_m2, nearest_address_m), PROMPT_ai_check.md, PROMPT_luca_tags.md
"""
import os

from ..checks import render
from .chips import cut, redo, views_of
from .exports import how_found


def keys(C):
    """The possible adds with x, y (proj units) and their candidates.csv row."""
    import pandas as pd
    cc = pd.read_csv(C.site_dir('data', 'candidates.csv'), dtype=str)
    ad = cc[cc.suggested_action.str.startswith('Possible add')].copy(); ad['k'] = ad.key.str.lower()
    X = pd.concat([pd.read_csv(C.w(f))[['key', 'x', 'y']] for f in ['cand_e.csv', 'cand_ab.csv', 'cand_l.csv', 'cand_a2.csv']
                   if os.path.exists(C.w(f))]).drop_duplicates('key')
    K = X[X.key.isin(set(ad.k))]
    assert len(K) == len(ad), 'a possible add has no coordinates'
    return K, ad.set_index('k')


def views(C, K):
    """768-px views (W/chips_hr), the 4x2 panels and the site's strips for the possible adds K."""
    import numpy as np, geopandas as gpd
    from ..imagery import Views
    from ..panels import hires, strip
    HR = C.w('chips_hr'); V = Views(C, out=768, hires=True)
    cut(C, K, HR, V, C.workers)
    bad = [k for k in K.key if views_of(HR, k) != views_of(C.w('chips'), k)]
    if bad: print('redo', len(bad)); cut(C, redo(K, HR, bad), HR, V, C.workers)
    AD = gpd.read_file(C.w('addr_scored2.gpkg')).to_crs(C.proj_crs); AX = np.c_[AD.geometry.x, AD.geometry.y]
    out = C.w('aicheck', 'adds_panels'); os.makedirs(out, exist_ok=True)
    print('panels', sum(hires(r.key, r.x, r.y, HR, AX, C.FT, out) for r in K.itertuples()))
    os.makedirs(C.site_dir('hires'), exist_ok=True)
    print('strips', len(K), round(sum(strip(k, HR, C.site_dir('hires')) for k in K.key) / 1e6, 1), 'MB')


def batches(C, K, ad):
    """Occupancy batches (key) and LUCA tagger batches (key, how_found, size_m2, nearest_address_m)."""
    nb = C.review.batches
    for i in range(nb.adds): K[['key']].iloc[i::nb.adds].to_csv(C.w('aicheck', f'adds_batch_{i}.csv'), index=False)
    T = K[['key']].copy(); a = ad.loc[T.key]
    T['how_found'] = [how_found(k, s) for k, s in zip(a.key, a.same_spot_as.fillna(''))]
    T['size_m2'] = a.size_m2.values; T['nearest_address_m'] = a.nearest_address_m.values
    for i in range(nb.tags): T.iloc[i::nb.tags].to_csv(C.w('aicheck', f'tags_batch_{i}.csv'), index=False)
    render(C, 'ai_check', 'ai_check', batches_ae=nb.ae, batches_bl=nb.bl, batches_p=nb.p)
    render(C, 'luca_tags', 'luca_tags', batches=nb.tags)


def run(C):
    K, ad = keys(C); K.to_csv(C.w('aicheck', 'adds_keys.csv'), index=False); print('possible adds', len(K))
    views(C, K); batches(C, K, ad)
