"""Small helpers for ArcGIS feature-service queries clipped to the pilot area polygon (AREA, default $R/data/pd_area.geojson)."""
import json, os, sys, time, requests, geopandas as gpd
from shapely.geometry import mapping
S = requests.Session()
def poly(simp=0.002):
    a = gpd.read_file(os.environ.get('AREA', os.environ.get('R', 'out/palmdale_ca') + '/data/pd_area.geojson')).geometry.iloc[0].simplify(simp)
    rings = []
    for p in getattr(a, 'geoms', [a]):
        rings.append([list(c) for c in p.exterior.coords])
        rings += [[list(c) for c in i.coords] for i in p.interiors]
    return json.dumps({'rings': rings, 'spatialReference': {'wkid': 4326}})
def q(url, geom, **kw):
    d = dict(where='1=1', geometry=geom, geometryType='esriGeometryPolygon', inSR=4326, spatialRel='esriSpatialRelIntersects', f='json')
    d.update(kw)
    for i in range(5):
        try:
            r = S.post(url + '/query', data=d, timeout=180); r.raise_for_status(); j = r.json()
            if 'error' in j: raise RuntimeError(j['error'])
            return j
        except Exception as e:
            print('retry', i, e, file=sys.stderr); time.sleep(3 * (i + 1))
    raise SystemExit('failed ' + url)
