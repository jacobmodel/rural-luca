"""Per-county configuration shared by every pipeline step.

Load with:  from rlconfig import load; C = load()
The config path comes from the RL_CONFIG environment variable (run.sh sets it),
falling back to configs/martin_ky.json.

Paths:
  C.D  = <out_dir>/data   downloads and first-stage products (was data/ky in the pilot)
  C.W  = <out_dir>/work   derived products, candidates, chips, model output (was work/ky)
  C.FT = projected-CRS units per metre (3937/1200 for US survey feet, 1.0 for metres)
  C.M_PER_UNIT = metres per projected-CRS unit
"""
import json, os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
UNITS = {'us_survey_ft': 3937 / 1200, 'ft': 1 / 0.3048, 'm': 1.0}       # units per metre
M_PER_UNIT = {'us_survey_ft': 1200 / 3937, 'ft': 0.3048, 'm': 1.0}  # metres per unit


class Cfg(dict):
    __getattr__ = dict.__getitem__


def _wrap(v):
    if isinstance(v, dict): return Cfg({k: _wrap(x) for k, x in v.items()})
    if isinstance(v, list): return [_wrap(x) for x in v]
    return v


def load(path=None):
    path = path or os.environ.get('RL_CONFIG') or os.path.join(ROOT, 'configs', 'martin_ky.json')
    if not os.path.isabs(path) and not os.path.exists(path): path = os.path.join(ROOT, path)
    C = _wrap(json.load(open(path)))
    out = C['out_dir'] if os.path.isabs(C['out_dir']) else os.path.join(ROOT, C['out_dir'])
    C['OUT'] = out; C['D'] = os.path.join(out, 'data'); C['W'] = os.path.join(out, 'work')
    C['FT'] = UNITS[C['proj_unit']]; C['M_PER_UNIT'] = M_PER_UNIT[C['proj_unit']]
    C['FIPS'] = C['state_fips'] + C['county_fips']
    for d in (C.D, C.W, os.path.join(C.W, 'det')): os.makedirs(d, exist_ok=True)
    return C


def d(C, *p): return os.path.join(C.D, *p)
def w(C, *p): return os.path.join(C.W, *p)


def s3fs(region):
    """Anonymous pyarrow S3 filesystem. Honours HTTPS_PROXY and a CA bundle in
    CURL_CA_BUNDLE / SSL_CERT_FILE if they are set (optional)."""
    import pyarrow.fs as fs
    kw = dict(anonymous=True, region=region)
    if os.environ.get('HTTPS_PROXY'): kw['proxy_options'] = os.environ['HTTPS_PROXY']
    ca = os.environ.get('CURL_CA_BUNDLE') or os.environ.get('SSL_CERT_FILE')
    if ca: kw['tls_ca_file_path'] = ca
    return fs.S3FileSystem(**kw)


def naip_items(C, bbox=None):
    """NAIP items from the Planetary Computer STAC (signed hrefs)."""
    import planetary_computer as pc
    from pystac_client import Client
    N = C.naip
    c = Client.open(N.stac_api, modifier=pc.sign_inplace)
    return list(c.search(collections=[N.collection], bbox=bbox or N.search_bbox,
                         query={'naip:year': {'eq': str(N.year)}, 'naip:state': {'eq': N.state}}).items())


if __name__ == '__main__':
    import sys
    C = load(sys.argv[1] if len(sys.argv) > 1 else None)
    print(json.dumps({k: C[k] for k in ['name', 'FIPS', 'proj_crs', 'metric_crs', 'FT', 'OUT', 'D', 'W']}, indent=1))
