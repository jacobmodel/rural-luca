"""Per-county configuration: configs/defaults.json, overlaid by one county file, plus derived values.

    from rural_luca.config import load
    C = load('21115')            # FIPS, county name ('johnson'), or a path to a JSON file
    C.d('fema.parquet')          # <out_dir>/data/...   downloads and first-stage layers
    C.w('cand_e.csv')            # <out_dir>/work/...   scored layers, queues, chips, AI-check sets
    C.site_dir('data')           # <out_dir>/site/...   the static site
    C.cache('kyfromabove', ...)  # <cache_dir>/...      statewide downloads shared by every county

Keys set to null in the files are derived here (see `_derive`). Two are only known after a step has run and are
read back from its output: `bbox` (step overture, from the county outline) and `obliques.eo_gpkgs` (step indexes).
This module imports only the standard library, so the lidar worker can load it in the PDAL environment.
"""
import csv, glob, json, os, re

from . import geo

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONFIGS = os.path.join(ROOT, 'configs')


class Cfg(dict):
    """A dict with attribute access (C.lidar.workers) and the output path helpers."""
    __getattr__ = dict.__getitem__

    def __setattr__(self, k, v): self[k] = v

    def d(self, *p): return os.path.join(self.OUT, 'data', *p)
    def w(self, *p): return os.path.join(self.OUT, 'work', *p)
    def site_dir(self, *p): return os.path.join(self.OUT, 'site', *p)
    def cache(self, *p): return os.path.join(self.CACHE, *p)
    def repo(self, *p): return os.path.join(ROOT, *p)
    def out(self, rel): return os.path.join(self.OUT, rel)


def _wrap(v):
    if isinstance(v, dict): return Cfg({k: _wrap(x) for k, x in v.items()})
    if isinstance(v, list): return [_wrap(x) for x in v]
    return v


def merge(base, over):
    """Deep merge: dicts merge key by key, anything else in `over` replaces `base`."""
    out = dict(base)
    for k, v in over.items():
        out[k] = merge(out[k], v) if isinstance(v, dict) and isinstance(out.get(k), dict) else v
    return out


def counties(state_fips='21'):
    """{fips: row} from configs/ky_counties.csv (Census 2020 gazetteer: name, land area, interior point)."""
    with open(os.path.join(CONFIGS, 'ky_counties.csv')) as f:
        return {r['fips']: r for r in csv.DictReader(f) if r['fips'].startswith(state_fips)}


def find(county):
    """Path of the county config file for a FIPS code, a county name or a path; None if there is none."""
    if county.endswith('.json'):
        return county if os.path.isabs(county) or os.path.exists(county) else os.path.join(ROOT, county)
    for f in sorted(glob.glob(os.path.join(CONFIGS, '*.json'))):
        if os.path.basename(f) == 'defaults.json': continue
        c = json.load(open(f))
        if county in (c.get('fips'), c.get('name'), os.path.basename(f)[:-5]): return f
    return None


def fips_of(county, table):
    """'21115', '115' or 'johnson' / 'Johnson County' -> '21115'."""
    if re.fullmatch(r'\d{5}', county): return county
    if re.fullmatch(r'\d{1,3}', county): return '21' + county.zfill(3)
    name = county.lower().replace('_ky', '').replace('_', ' ').removesuffix(' county').strip()
    hit = [f for f, r in table.items() if r['name'].lower().removesuffix(' county') == name]
    if len(hit) != 1: raise SystemExit(f'unknown county {county!r}: give a FIPS code such as 21115')
    return hit[0]


def load(county=None, out_dir=None):
    """Load and resolve the config for one county (default: $RL_CONFIG, then Martin)."""
    county = county or os.environ.get('RL_CONFIG') or '21159'
    raw = json.load(open(os.path.join(CONFIGS, 'defaults.json')))
    path = find(county)
    if path: raw = merge(raw, json.load(open(path)))
    elif county.endswith('.json'): raise SystemExit(f'no such config: {county}')
    table = counties(raw['state_fips'])
    if 'fips' not in raw: raw['fips'] = fips_of(raw.get('county_fips') or county, table)
    C = _wrap(raw); C.CONFIG = path
    _derive(C, table[C.fips], out_dir)
    return C


def _derive(C, row, out_dir=None):
    C.county_fips = C.fips[2:]
    C.setdefault('county_name', row['name'])
    short = C.county_name.removesuffix(' County')
    C.setdefault('name', f'{short.lower().replace(" ", "_")}_{C.state_abbr}')
    C.setdefault('title', f'{C.county_name}, {C.state_name}')
    C.FIPS = C.fips
    C.interior = (float(row['lon']), float(row['lat']))
    C.land_sqmi = float(row['land_sqmi'])
    C.metric_crs = C.metric_crs or geo.utm_crs(C.interior[0])
    C.FT = geo.UNITS_PER_M[C.proj_unit]
    C.M_PER_UNIT = 1 / C.FT
    out = C.out_dir.format(name=C.name)
    C.OUT = os.path.abspath(out_dir) if out_dir else out if os.path.isabs(out) else os.path.join(ROOT, out)
    C.CACHE = C.cache_dir if os.path.isabs(C.cache_dir) else os.path.join(ROOT, C.cache_dir)
    C.census.luca_dir = C.census.luca_dir.format(state_fips=C.state_fips)
    C.census.luca_url = C.census.luca_url or C.census.luca_dir + geo.luca_file(C.fips)
    C.census.tiger_blocks_url = C.census.tiger_blocks_url.format(state_fips=C.state_fips)
    C.ortho.tile_plan_lat = C.ortho.tile_plan_lat or C.interior[1]
    resolve_late(C)


def resolve_late(C):
    """Fill the values that come from step outputs: bbox (step overture) and the oblique EO files (step indexes).
    Safe to call again after those steps; it never overrides a value set in a config file."""
    if C.bbox is None and os.path.exists(C.d('county_bbox.json')):
        C.bbox = json.load(open(C.d('county_bbox.json')))
    if C.bbox is not None:
        C.naip.search_bbox = C.naip.search_bbox or geo.pad_bbox(C.bbox, 0.05)
        x0, y0, x1, y1 = C.bbox
        C.site.map_bounds = C.site.map_bounds or [[y0, x0], [y1, x1]]
        C.site.max_bounds = C.site.max_bounds or [[y0 - 0.15, x0 - 0.15], [y1 + 0.15, x1 + 0.15]]
    if C.obliques.eo_gpkgs is None and os.path.exists(C.d('meta', 'oblique_seasons.json')):
        C.obliques.eo_gpkgs = json.load(open(C.d('meta', 'oblique_seasons.json')))['eo_gpkgs']
    return C


def save_resolved(C):
    """Write the resolved config next to the outputs (for subprocesses and for the record)."""
    os.makedirs(C.OUT, exist_ok=True)
    p = os.path.join(C.OUT, 'config.resolved.json')
    json.dump(C, open(p, 'w'), indent=1, default=str)
    return p


def load_resolved(path):
    """Load a config written by save_resolved (no re-derivation)."""
    return _wrap(json.load(open(path)))
