"""Which sweep tiles could hold a home (optional; for step sweep). The county is cut into tile_m tiles (512 model
pixels at 0.3 m) on a cell_m analysis grid in the sweep CRS (metres). A tile is kept if
    ((open >= open_m2) or (within road_m of a road)) and (flat >= flat_m2)
where open = area not tree cover (ESA WorldCover 2021, class 10) and flat = area of slope <= flat_pct percent
(KyFromAbove Phase 3 DEM, read at overview level dem_overview_level and resampled to the grid).
Only the DEM tiles touching the county are read (windowed COG reads, `workers` at a time); their keys come from
the cached S3 listing.
out: W/sweep/tiles.parquet (i, j, flat<p>, open, inc, road, keep; tile polygons), W/sweep/screen.json
"""
import json, os

FLAT = (15, 20, 25, 30)


def grid(bounds, T, R):
    """Origin, tile counts and cells per tile side for a tile size T and cell size R (both metres)."""
    import numpy as np
    x0, y0, x1, y1 = bounds; x0 = np.floor(x0 / T) * T; y0 = np.floor(y0 / T) * T
    return x0, y0, int(np.ceil((x1 - x0) / T)), int(np.ceil((y1 - y0) / T)), int(round(T / R))


def block_sum(a, ny, nx, k):
    """Sum of a (ny*k, nx*k) array over k x k blocks."""
    return a[:ny * k, :nx * k].reshape(ny, k, nx, k).sum(axis=(1, 3))


def dem(C, county_proj, shape, tr, crs):
    """The KyFromAbove DEM (metres) on the analysis grid."""
    import numpy as np, rasterio
    from concurrent.futures import ThreadPoolExecutor
    from rasterio.warp import Resampling, reproject
    from ..kyfromabove import county_tiles, dem_keys
    KM = dem_keys(C); names = county_tiles(C, county_proj)
    print('DEM tiles', len(names), 'listed', sum(n in KM for n in names))

    def rd(nm):
        if nm not in KM: return None
        try:
            with rasterio.open('/vsicurl/' + C.dem.base_url + KM[nm], overview_level=C.sweep.dem_overview_level) as r:
                return r.read(1, masked=True).filled(np.nan).astype('float32'), r.transform, r.crs
        except Exception as ex:
            print('dem read', nm, ex); return None
    out = np.full(shape, np.nan, 'float32'); miss = 0
    with ThreadPoolExecutor(C.workers) as ex:
        for g in ex.map(rd, names):
            if g is None: miss += 1; continue
            a, t_, cr = g; o = np.full(shape, np.nan, 'float32')
            reproject(a, o, src_transform=t_, src_crs=cr, dst_transform=tr, dst_crs=crs, resampling=Resampling.bilinear, src_nodata=np.nan, dst_nodata=np.nan)
            m = np.isfinite(o); out[m] = o[m] * C.M_PER_UNIT    # feet to metres
    print('DEM tiles missing', miss)
    return out


def tree_cover(C, lonlat_bounds, shape, tr, crs):
    """ESA WorldCover 2021 tree cover (class 10) on the analysis grid."""
    import numpy as np, rasterio
    from rasterio.warp import Resampling, reproject
    from rasterio.windows import from_bounds
    from ..geo import pad_bbox, worldcover_tiles
    b = pad_bbox(lonlat_bounds, 0.02); wc = np.zeros(shape, 'uint8')
    for t in worldcover_tiles(b):
        o = np.zeros(shape, 'uint8')
        with rasterio.open('/vsicurl/' + C.sweep.worldcover_url.format(tile=t)) as r:
            win = from_bounds(*b, r.transform)
            reproject(r.read(1, window=win, boundless=True, fill_value=0), o, src_transform=r.window_transform(win), src_crs=r.crs,
                      dst_transform=tr, dst_crs=crs, resampling=Resampling.nearest)
        wc[o > 0] = o[o > 0]
    return wc == 10


def run(C):
    import geopandas as gpd, numpy as np, pandas as pd
    from rasterio.features import geometry_mask
    from rasterio.transform import from_origin
    from shapely.geometry import box
    from ..geo import gdf_wkb
    SW = C.sweep; crs = SW.crs or C.metric_crs; os.makedirs(C.w('sweep'), exist_ok=True)
    co = gpd.read_file(C.d('county.gpkg')); c = co.to_crs(crs).union_all()
    T = SW.tile_m; x0, y0, nx, ny, k = grid(c.bounds, T, SW.cell_m); R = T / k
    H, W = ny * k, nx * k; tr = from_origin(x0, y0 + ny * T, R, R)
    z = dem(C, co.to_crs(C.proj_crs).union_all(), (H, W), tr, crs)
    gy, gx = np.gradient(z, R); slope = np.hypot(gx, gy) * 100      # percent
    tree = tree_cover(C, co.to_crs(4326).total_bounds, (H, W), tr, crs)
    inc = ~geometry_mask([c], out_shape=(H, W), transform=tr); cell = R * R
    S = {f'flat{p}': block_sum((slope <= p) & inc, ny, nx, k) * cell for p in FLAT}
    S['open'] = block_sum(~tree & inc, ny, nx, k) * cell; S['inc'] = block_sum(inc, ny, nx, k) * cell
    jj, ii = np.nonzero(S['inc'] > 0)
    t = pd.DataFrame(dict(i=ii, j=jj, **{n: v[jj, ii].astype(float) for n, v in S.items()})).sort_values(['j', 'i']).reset_index(drop=True)
    t = gpd.GeoDataFrame(t, geometry=[box(x0 + i * T, y0 + (ny - 1 - j) * T, x0 + i * T + T, y0 + (ny - 1 - j) * T + T) for i, j in zip(t.i, t.j)], crs=crs)
    s = gdf_wkb(pd.read_parquet(C.d('segments.parquet'), columns=['geometry', 'class'])).to_crs(crs)
    s = s[s.intersects(c) & ~s['class'].isin(SW.road_exclude_classes)]
    t['road'] = t.intersects(s.buffer(SW.road_m).union_all())
    t['keep'] = ((t.open >= SW.open_m2) | t.road) & (t[f'flat{SW.flat_pct}'] >= SW.flat_m2)
    t.to_parquet(C.w('sweep', 'tiles.parquet'))
    a = gdf_wkb(pd.read_parquet(C.d('addresses.parquet'), columns=['geometry'])).to_crs(crs); a = a[a.within(c)]
    kept = gpd.sjoin(a, t[['geometry', 'keep']], predicate='within').keep
    sc = dict(tiles=len(t), tiles_kept=int(t.keep.sum()), keep_e911_pct=round(100 * kept.mean(), 1))
    json.dump(sc, open(C.w('sweep', 'screen.json'), 'w'), indent=1); print(sc)
