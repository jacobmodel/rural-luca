"""CRS, units and tile-grid helpers. Pure functions; geopandas helpers import it lazily."""
import math

UNITS_PER_M = {'us_survey_ft': 3937 / 1200, 'ft': 1 / 0.3048, 'm': 1.0}   # projected-CRS units per metre


def utm_zone(lon):
    """UTM zone number for a longitude (Kentucky: 16 west of 84 W, 17 east of it)."""
    return int(math.floor((lon + 180) / 6)) % 60 + 1


def utm_crs(lon, datum='NAD83'):
    """EPSG code of the northern-hemisphere UTM zone for a longitude: NAD83 (269zz) or WGS84 (326zz)."""
    return f'EPSG:{(26900 if datum == "NAD83" else 32600) + utm_zone(lon)}'


def pad_bbox(b, pad):
    """Grow a (x0, y0, x1, y1) box by `pad` on every side."""
    return [round(b[0] - pad, 4), round(b[1] - pad, 4), round(b[2] + pad, 4), round(b[3] + pad, 4)]


def luca_file(fips):
    """Census LUCA block-count file name for a county government (inferred from published files):
    '2' + state + county + '00000', e.g. 21159 -> Census_Address_Block_Counts_22115900000.txt."""
    return f'Census_Address_Block_Counts_2{fips}00000.txt'


# ---- KyFromAbove 5,000 ft tile grid (lidar COPC and DEM), EPSG:3089 US survey feet
def ky_tile(x, y, grid=5000, row0=872, col0=755):
    """(row, col) of the KyFromAbove tile holding a point: row = row0 - y // grid, col = x // grid - col0."""
    return row0 - int(y // grid), int(x // grid) - col0


def ky_tile_name(row, col):
    return f'N{row:03d}E{col:03d}'


def ky_tiles(bounds, grid=5000, row0=872, col0=755):
    """Every (row, col) whose tile touches the (x0, y0, x1, y1) box, in proj units, column-major as the pilot."""
    x0, y0, x1, y1 = bounds
    return [(row0 - j, i - col0) for i in range(int(x0 // grid), int(x1 // grid) + 1)
            for j in range(int(y0 // grid), int(y1 // grid) + 1)]


def ky_tile_box(row, col, grid=5000, row0=872, col0=755):
    """(x0, y0, x1, y1) of a tile, in proj units."""
    i, j = col + col0, row0 - row
    return i * grid, j * grid, (i + 1) * grid, (j + 1) * grid


def work_tiles(bounds, size):
    """Square work tiles of `size` covering a box, aligned to multiples of `size` (x outer, y inner)."""
    x0, y0, x1, y1 = bounds
    sx, sy = x0 // size * size, y0 // size * size
    nx, ny = math.ceil((x1 - sx) / size), math.ceil((y1 - sy) / size)
    return [[sx + i * size, sy + j * size, sx + i * size + size, sy + j * size + size] for i in range(nx) for j in range(ny)]


def worldcover_tiles(bounds):
    """ESA WorldCover 3x3 degree tile names covering a lon/lat box, e.g. N36W084 (lower-left corner)."""
    x0, y0, x1, y1 = bounds
    out = []
    for lat in range(int(math.floor(y0 / 3) * 3), int(math.floor(y1 / 3) * 3) + 1, 3):
        for lon in range(int(math.floor(x0 / 3) * 3), int(math.floor(x1 / 3) * 3) + 1, 3):
            out.append(f'{"N" if lat >= 0 else "S"}{abs(lat):02d}{"E" if lon >= 0 else "W"}{abs(lon):03d}')
    return out


# ---- geopandas helpers
def gdf_wkb(df, crs=4326, columns=None):
    """GeoDataFrame from an Overture parquet table (WKB geometry column)."""
    import geopandas as gpd, shapely
    keep = df[columns] if columns is not None else df.drop(columns=['geometry'])
    return gpd.GeoDataFrame(keep, geometry=shapely.from_wkb(df.geometry.values), crs=crs)


def nearest(src, tgt, max_distance, scale=1.0):
    """Distance from each row of `src` to the nearest geometry of `tgt` within max_distance (NaN if none),
    divided by `scale`. Indexed like src. Uses the spatial index: no all-pairs join."""
    import geopandas as gpd
    j = gpd.sjoin_nearest(src[['geometry']], tgt[['geometry']], how='left', max_distance=max_distance, distance_col='_d')
    return (j.groupby(level=0)._d.min() / scale).reindex(src.index)


def dedupe(D, min_overlap=0.5):
    """Merge one building seen from overlapping model windows: walking from the highest score down, drop any
    detection that overlaps a kept one by at least min_overlap of the smaller area (0: any contact).
    D must be sorted by score, descending, with a RangeIndex. Returns the kept positions."""
    import numpy as np
    taken = np.zeros(len(D), bool); keep = []; sidx = D.sindex; G = D.geometry.values
    for i, g in enumerate(G):
        if taken[i]: continue
        keep.append(i)
        for j in sidx.query(g, predicate='intersects'):
            if j != i and not taken[j] and (min_overlap <= 0 or g.intersection(G[j]).area >= min_overlap * min(g.area, G[j].area)):
                taken[j] = True
    return keep
