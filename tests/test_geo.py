import math

import numpy as np
import pytest

from rural_luca import geo


@pytest.mark.parametrize('lon, zone', [(-82.51, 17), (-82.83, 17), (-82.41, 17), (-84.0, 17), (-84.01, 16), (-85.66, 16), (-89.19, 16)])
def test_utm_zone(lon, zone):
    assert geo.utm_zone(lon) == zone


def test_utm_crs():
    assert geo.utm_crs(-82.5) == 'EPSG:26917'           # NAD83 / UTM 17N (eastern Kentucky)
    assert geo.utm_crs(-89.2) == 'EPSG:26916'           # far western Kentucky
    assert geo.utm_crs(-82.5, 'WGS84') == 'EPSG:32617'


def test_units():
    assert geo.UNITS_PER_M['us_survey_ft'] == pytest.approx(3.280833333)
    assert 1 / geo.UNITS_PER_M['us_survey_ft'] == pytest.approx(1200 / 3937)


def test_ky_tile_naming():
    # i = x // 5000, j = y // 5000 in EPSG:3089 feet; name N{872-j:03d}E{i-755:03d}
    x, y = (248 + 755) * 5000 + 1, (872 - 80) * 5000 + 4999
    assert geo.ky_tile(x, y) == (80, 248)
    assert geo.ky_tile_name(*geo.ky_tile(x, y)) == 'N080E248'
    assert geo.ky_tile_name(7, 3) == 'N007E003'


def test_ky_tile_box_round_trip():
    for r, c in [(80, 248), (1, 1), (120, 300)]:
        x0, y0, x1, y1 = geo.ky_tile_box(r, c)
        assert (x1 - x0, y1 - y0) == (5000, 5000)
        assert geo.ky_tile((x0 + x1) / 2, (y0 + y1) / 2) == (r, c)


def test_ky_tiles_column_major():
    x0, y0 = 1003 * 5000 + 10, 792 * 5000 + 10
    t = geo.ky_tiles((x0, y0, x0 + 5000, y0 + 5000))
    assert t == [(80, 248), (79, 248), (80, 249), (79, 249)]


def test_work_tiles_match_arange():
    b, s = (1234.5, -987.0, 9876.0, 5432.1), 1250
    t = geo.work_tiles(b, s)
    xs = np.arange(b[0] // s * s, b[2], s); ys = np.arange(b[1] // s * s, b[3], s)
    assert t == [[x, y, x + s, y + s] for x in xs for y in ys]
    assert all(t0[2] - t0[0] == s for t0 in t)


def test_worldcover_tiles():
    assert geo.worldcover_tiles((-82.8, 37.6, -82.3, 38.0)) == ['N36W084']
    assert geo.worldcover_tiles((-84.5, 38.9, -83.5, 39.1)) == ['N36W087', 'N36W084', 'N39W087', 'N39W084']


def test_luca_file():
    # the shipped Martin file, data/martin_ky/Census_Address_Block_Counts_22115900000.txt
    assert geo.luca_file('21159') == 'Census_Address_Block_Counts_22115900000.txt'
    assert geo.luca_file('21115') == 'Census_Address_Block_Counts_22111500000.txt'


def test_pad_bbox():
    assert geo.pad_bbox([-82.8, 37.6, -82.3, 38.0], 0.05) == [-82.85, 37.55, -82.25, 38.05]
    assert not math.isnan(sum(geo.pad_bbox([0, 0, 1, 1], 0)))
