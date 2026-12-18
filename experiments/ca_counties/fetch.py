"""Pull the public layers inside the pilot area. No street, owner or mailing fields are requested.
Writes $R/data/<name>.parquet.
usage: COUNTY=napa python fetch.py addr parcels outlines fema [yrbuilt]"""
import json, os, sys, concurrent.futures as cf
import geopandas as gpd, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import p, post, area_rings, CFG

LAYERS = CFG['layers']
GEOM = dict(geometryType='esriGeometryPolygon', inSR=4326, spatialRel='esriSpatialRelIntersects')


def run(name):
    url, fields = LAYERS[name]; out = p('data', name + '.parquet')
    if os.path.exists(out): return print(name, 'exists')
    g = area_rings()
    ids = sorted(post(url + '/query', dict(where='1=1', geometry=g, returnIdsOnly='true', f='json', **GEOM))['objectIds'] or [])
    print(name, len(ids), 'ids', flush=True)
    chunks = [ids[i:i + 400] for i in range(0, len(ids), 400)]

    def one(c):
        d = dict(where='1=1', objectIds=','.join(map(str, c)), outFields=fields, outSR=4326, f='geojson')
        return post(url + '/query', d)['features']
    feats = []
    with cf.ThreadPoolExecutor(4) as ex:
        for fs in ex.map(one, chunks): feats += fs
    tmp = out + '.geojson'
    json.dump(dict(type='FeatureCollection', features=feats), open(tmp, 'w'))
    gdf = gpd.read_file(tmp); os.remove(tmp)
    gdf.to_parquet(out)
    print(name, 'done', len(gdf), flush=True)


if __name__ == '__main__':
    for n in sys.argv[1:]: run(n)
