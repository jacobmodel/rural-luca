"""KyFromAbove (Commonwealth of Kentucky) indexes: tile names, the DEM key listing and oblique seasons.

Statewide listings and indexes are cached under <cache_dir>/kyfromabove/ and shared by every county.
"""
import os, re

from . import geo
from .remote import cached_json, download, s3_list

TILE = re.compile(r'N(\d{3})E(\d{3})_')
SEASON = re.compile(r'KY_KYAPED_(\d{4}_Season\d)_3IN_ImageFrameBoundary\.gpkg$')


def dem_keys(C):
    """{'N080E248': key} for every Phase 3 DEM COG, listed from S3 once (names carry a year that varies by tile).
    Where a tile has several keys the last in S3's sorted listing wins (the newest year)."""
    D = C.dem
    keys = cached_json(C.cache('kyfromabove', 'dem_keys.json'), lambda: s3_list(D.bucket, D.prefix, D.s3_region))
    out = {}
    for k in sorted(keys):
        m = TILE.search(k)
        if m and k.endswith('.tif'): out[f'N{m.group(1)}E{m.group(2)}'] = k
    return out


def county_tiles(C, geom):
    """Names of the 5,000 ft tiles touching a geometry in proj_crs, in the pilot's order."""
    from shapely.geometry import box
    L = C.lidar
    return [geo.ky_tile_name(r, c) for r, c in geo.ky_tiles(geom.bounds, L.grid, L.name_row0, L.name_col0)
            if box(*geo.ky_tile_box(r, c, L.grid, L.name_row0, L.name_col0)).intersects(geom)]


def oblique_seasons(C):
    """Seasons with oblique flight information, listed from S3: {season: (boundary url, EO url)}."""
    O = C.obliques; bucket = 'kyfromabove'
    keys = cached_json(C.cache('kyfromabove', 'oblique_flight_info.json'), lambda: s3_list(bucket, O.flight_info_prefix))
    base = f'https://{bucket}.s3.us-west-2.amazonaws.com/'
    out = {}
    for k in keys:
        m = SEASON.search(k)
        if m: out[m.group(1)] = (base + k, base + k.replace('ImageFrameBoundary', 'ImageFrameEO'))
    return out


def eo_for_county(C, county_proj):
    """EO GeoPackages of the seasons whose frame boundary covers at least eo_min_cover of the county, by cover."""
    import geopandas as gpd
    rows = []
    for s, (bnd, eo) in sorted(oblique_seasons(C).items()):
        g = gpd.read_file(download(bnd, C.cache('kyfromabove', os.path.basename(bnd)))).to_crs(C.proj_crs).union_all()
        rows.append((g.intersection(county_proj).area / county_proj.area, s, eo))
    rows.sort(reverse=True)
    keep = [r for r in rows if r[0] >= C.obliques.eo_min_cover]
    return dict(eo_gpkgs=[r[2] for r in keep], cover={r[1]: round(r[0], 3) for r in rows})
