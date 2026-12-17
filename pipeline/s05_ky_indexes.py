# Step 5. KENTUCKY-SPECIFIC. KyFromAbove tile indexes and oblique exterior orientation.
#  - Phase 3 ortho tile index -> county subset (aws_url of each 3-inch COG tile)
#  - Phase 3 point cloud tile index -> list of tile names that exist (some edge tiles fall outside Kentucky)
#  - Oblique exterior orientation (one row per frame: ID, X, Y, Z, Omega, Phi, Kappa, camera) for the zone
#    bounds padded by eo_bbox_pad, read through GDAL /vsicurl with a bbox filter
# out: D/meta/ortho_index.gpkg, D/meta/pc_index_county.gpkg, D/pc_names.json, D/eo.parquet
# Another state: replace this step. See README "Substituting the Kentucky steps".
import os, json, urllib.request, geopandas as gpd, pandas as pd, pyogrio
from rlconfig import load, d
C = load(); os.makedirs(d(C, 'meta'), exist_ok=True)
if C.ortho.source != 'kyfromabove_phase3' or C.lidar.source != 'kyfromabove_phase3':
    # TODO (other states): write D/meta/ortho_index.gpkg (columns aws_url + footprint) for a public ortho if there
    # is one, or skip it and use NAIP only (model.source = "naip"); write D/pc_names.json for the lidar source;
    # set obliques.enabled = false unless public frames with exterior orientation exist. Not implemented.
    raise NotImplementedError('step 5 only knows the KyFromAbove indexes; see README "Substituting the Kentucky steps"')
cty = gpd.read_file(d(C, 'county.gpkg'))
ov = C.ortho.index_crs_override
# ortho tile index
f = d(C, 'meta', 'ortho_index_state.gpkg')
if not os.path.exists(f): urllib.request.urlretrieve(C.ortho.tile_index_url, f)
g = gpd.read_file(f).set_crs(ov, allow_override=True)
h = g[g.intersects(cty.to_crs(ov).union_all())]; h.to_file(d(C, 'meta', 'ortho_index.gpkg')); print('ortho tiles', len(h))
# point cloud tile index
f = d(C, 'meta', 'pc_index_state.gpkg')
if not os.path.exists(f): urllib.request.urlretrieve(C.lidar.tile_index_url, f)
g = gpd.read_file(f, layer=C.lidar.tile_index_layer)
json.dump(sorted(set(g.tilename)), open(d(C, 'pc_names.json'), 'w')); print('point cloud tiles statewide', g.tilename.nunique())
g = g.set_crs(ov, allow_override=True); h = g[g.intersects(cty.to_crs(ov).union_all())]; h.to_file(d(C, 'meta', 'pc_index_county.gpkg')); print('point cloud tiles in county', len(h))
# oblique exterior orientation
if C.obliques.enabled:
    z = gpd.read_file(d(C, 'zone.gpkg')).to_crs(C.proj_crs); x0, y0, x1, y1 = z.total_bounds; p = C.obliques.eo_bbox_pad
    E = pd.concat([pyogrio.read_dataframe('/vsicurl/' + u, bbox=(x0 - p, y0 - p, x1 + p, y1 + p)).drop(columns='geometry') for u in C.obliques.eo_gpkgs], ignore_index=True)
    E.to_parquet(d(C, 'eo.parquet')); print('oblique frames', len(E))
