"""Network access: anonymous S3, cached downloads, S3 key listings and GDAL settings.

Every source is public and read anonymously. Proxy and certificate settings come from the environment
(HTTPS_PROXY; a CA bundle in CURL_CA_BUNDLE, SSL_CERT_FILE or REQUESTS_CA_BUNDLE); nothing here changes them.
"""
import json, os, re, shutil, time, urllib.parse, urllib.request


def ca_bundle():
    for k in ('CURL_CA_BUNDLE', 'SSL_CERT_FILE', 'REQUESTS_CA_BUNDLE', 'AWS_CA_BUNDLE'):
        if os.environ.get(k): return os.environ[k]
    return None


def gdal_env():
    """Defaults for GDAL's /vsicurl/ reads: no directory listings, the proxy and CA bundle from the environment."""
    os.environ.setdefault('GDAL_DISABLE_READDIR_ON_OPEN', 'EMPTY_DIR')
    if os.environ.get('HTTPS_PROXY'): os.environ.setdefault('GDAL_HTTP_PROXY', os.environ['HTTPS_PROXY'])
    if ca_bundle(): os.environ.setdefault('CURL_CA_BUNDLE', ca_bundle())


def s3fs(region):
    """Anonymous pyarrow S3 filesystem (proxy and CA bundle from the environment, if set)."""
    import pyarrow.fs as fs
    kw = dict(anonymous=True, region=region)
    if os.environ.get('HTTPS_PROXY'): kw['proxy_options'] = os.environ['HTTPS_PROXY']
    if ca_bundle(): kw['tls_ca_file_path'] = ca_bundle()
    return fs.S3FileSystem(**kw)


def get(url, timeout=120, tries=4, **params):
    """GET a URL (query parameters as keywords) and return the body; retries with a pause on errors."""
    if params: url += ('&' if '?' in url else '?') + urllib.parse.urlencode(params)
    for k in range(tries):
        try:
            with urllib.request.urlopen(url, timeout=timeout) as r: return r.read()
        except Exception as e:
            if k == tries - 1: raise
            print('retry', url[:100], e, flush=True); time.sleep(5 * (k + 1))


def get_json(url, **kw): return json.loads(get(url, **kw))


def download(url, path):
    """Download once: skip if `path` exists; write to a temporary name and rename, so a stopped download
    is never mistaken for a finished one."""
    if os.path.exists(path): return path
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + '.part'
    with urllib.request.urlopen(url, timeout=600) as r, open(tmp, 'wb') as f: shutil.copyfileobj(r, f, 1 << 20)
    os.replace(tmp, path)
    return path


def exists(url, timeout=60):
    """True if a HEAD request for the URL succeeds."""
    try:
        with urllib.request.urlopen(urllib.request.Request(url, method='HEAD'), timeout=timeout) as r: return r.status < 400
    except Exception:
        return False


def s3_list(bucket, prefix, region='us-west-2'):
    """Every key under a prefix of a public bucket, via the S3 REST listing (ListObjectsV2, 1,000 per page)."""
    keys, token = [], None
    while True:
        q = {'list-type': 2, 'prefix': prefix, 'max-keys': 1000}
        if token: q['continuation-token'] = token
        t = get(f'https://{bucket}.s3.{region}.amazonaws.com/', **q).decode()
        keys += re.findall(r'<Key>([^<]+)</Key>', t)
        m = re.search(r'<NextContinuationToken>([^<]+)</NextContinuationToken>', t)
        if not m: return keys
        token = m.group(1)


def cached_json(path, make):
    """Return json at `path`, computing and saving it with make() the first time."""
    if os.path.exists(path): return json.load(open(path))
    v = make()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    json.dump(v, open(path, 'w'))
    return v
