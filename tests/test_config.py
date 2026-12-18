import pytest

from rural_luca import config


def test_martin_overrides():
    C = config.load('21159')
    assert C.name == 'martin_ky' and C.county_name == 'Martin County' and C.metric_crs == 'EPSG:32617'
    assert C.bbox == [-82.8, 37.6, -82.3, 38.0] and C.FT == pytest.approx(3937 / 1200)
    assert C.census.luca_url.endswith('/21/Census_Address_Block_Counts_22115900000.txt')
    assert C.apartments.official_units == 300 and C.workers == 6


@pytest.mark.parametrize('county', ['21115', '115', 'johnson', 'Johnson County'])
def test_new_county_needs_no_file(county, tmp_path):
    C = config.load(county, out_dir=str(tmp_path))
    assert C.fips == '21115' and C.name == 'johnson_ky' and C.title == 'Johnson County, Kentucky'
    assert C.metric_crs == 'EPSG:26917' and C.bbox is None and C.obliques.eo_gpkgs is None
    assert C.OUT == str(tmp_path) and C.d('x') == str(tmp_path / 'data' / 'x')
    assert C.census.luca_url.endswith('Census_Address_Block_Counts_22111500000.txt')
    assert C.ortho.tile_plan_lat == pytest.approx(37.847756)


def test_far_west_county_uses_zone_16(tmp_path):
    assert config.load('21075', out_dir=str(tmp_path)).metric_crs == 'EPSG:26916'      # Fulton


def test_late_values_come_from_step_outputs(tmp_path):
    import json
    (tmp_path / 'data' / 'meta').mkdir(parents=True)
    json.dump([-83.0, 37.6, -82.6, 38.0], open(tmp_path / 'data' / 'county_bbox.json', 'w'))
    json.dump({'eo_gpkgs': ['u1']}, open(tmp_path / 'data' / 'meta' / 'oblique_seasons.json', 'w'))
    C = config.load('21115', out_dir=str(tmp_path))
    assert C.bbox == [-83.0, 37.6, -82.6, 38.0] and C.naip.search_bbox == [-83.05, 37.55, -82.55, 38.05]
    assert C.site.map_bounds == [[37.6, -83.0], [38.0, -82.6]] and C.obliques.eo_gpkgs == ['u1']


def test_every_kentucky_county_resolves(tmp_path):
    t = config.counties()
    assert len(t) == 120
    crs = {config.load(f, out_dir=str(tmp_path)).metric_crs for f in t if f != '21159'}
    assert crs == {'EPSG:26916', 'EPSG:26917'}


def test_unknown_county():
    with pytest.raises(SystemExit):
        config.load('Atlantis')


def test_merge_is_deep():
    assert config.merge({'a': {'b': 1, 'c': 2}, 'd': 1}, {'a': {'b': 3}}) == {'a': {'b': 3, 'c': 2}, 'd': 1}
