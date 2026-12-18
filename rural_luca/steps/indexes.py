"""Kentucky only. KyFromAbove indexes for the county (statewide files cached once):
 - Phase 3 ortho tile index -> county subset (aws_url of each 3-inch COG tile);
 - Phase 3 point cloud tile index -> names of tiles that exist (some edge tiles fall outside Kentucky);
 - Phase 3 DEM keys (listed from S3) -> the county's tiles;
 - oblique seasons covering the county, and their exterior orientation (one row per frame) for the zone bounds
   padded by eo_bbox_pad, read through GDAL /vsicurl/ with a bbox filter (only the matching pages are fetched).
out: D/meta/ortho_index.gpkg, D/meta/pc_index_county.gpkg, D/pc_names.json, D/meta/dem_keys.json,
     D/meta/oblique_seasons.json, D/eo.parquet
"""
import json, os

from .. import kyfromabove as ky
from ..config import resolve_late
from ..remote import download


def run(C):
    import geopandas as gpd, pandas as pd, pyogrio
    if C.ortho.source != 'kyfromabove_phase3' or C.lidar.source != 'kyfromabove_phase3':
        raise NotImplementedError('step indexes only knows the KyFromAbove indexes; see README "Limits"')
    os.makedirs(C.d('meta'), exist_ok=True)
    cty = gpd.read_file(C.d('county.gpkg')); ov = C.ortho.index_crs_override; c3857 = cty.to_crs(ov).union_all()
    g = gpd.read_file(download(C.ortho.tile_index_url, C.cache('kyfromabove', 'ortho_index_state.gpkg'))).set_crs(ov, allow_override=True)
    h = g[g.intersects(c3857)]; h.to_file(C.d('meta', 'ortho_index.gpkg')); print('ortho tiles', len(h))
    g = gpd.read_file(download(C.lidar.tile_index_url, C.cache('kyfromabove', 'pc_index_state.gpkg')), layer=C.lidar.tile_index_layer)
    json.dump(sorted(set(g.tilename)), open(C.d('pc_names.json'), 'w')); print('point cloud tiles statewide', g.tilename.nunique())
    g = g.set_crs(ov, allow_override=True); h = g[g.intersects(c3857)]; h.to_file(C.d('meta', 'pc_index_county.gpkg')); print('point cloud tiles in county', len(h))
    cp = cty.to_crs(C.proj_crs).union_all()
    keys = ky.dem_keys(C); names = ky.county_tiles(C, cp)
    json.dump({n: keys[n] for n in names if n in keys}, open(C.d('meta', 'dem_keys.json'), 'w'))
    print('DEM tiles', sum(n in keys for n in names), 'of', len(names))
    if C.obliques.enabled:
        s = ky.eo_for_county(C, cp) if C.obliques.eo_gpkgs is None else dict(eo_gpkgs=C.obliques.eo_gpkgs)
        json.dump(s, open(C.d('meta', 'oblique_seasons.json'), 'w'), indent=1); resolve_late(C); print('oblique EO', s)
        z = gpd.read_file(C.d('zone.gpkg')).to_crs(C.proj_crs); x0, y0, x1, y1 = z.total_bounds; p = C.obliques.eo_bbox_pad
        E = pd.concat([pyogrio.read_dataframe('/vsicurl/' + u, bbox=(x0 - p, y0 - p, x1 + p, y1 + p)).drop(columns='geometry')
                       for u in C.obliques.eo_gpkgs], ignore_index=True)
        E.to_parquet(C.d('eo.parquet')); print('oblique frames', len(E))
