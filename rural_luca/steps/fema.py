"""FEMA USA Structures (ORNL) for the county, from the public ArcGIS feature service, filtered on the county FIPS,
in pages. Street address fields are not requested. The raw GeoJSON is kept; later steps read the GeoParquet copy.
out: D/fema.geojson, D/fema.parquet
"""
import json, os

from ..remote import get_json


def run(C):
    import geopandas as gpd
    U, where, page = C.fema.query_url, f"FIPS='{C.fips}'", C.fema.page
    raw = C.d('fema.geojson')
    if not os.path.exists(raw):
        n = get_json(U, where=where, returnCountOnly='true', f='json')['count']; print('count', n, flush=True)
        feats = []
        for off in range(0, n, page):
            feats += get_json(U, timeout=180, where=where, outFields=C.fema.out_fields, outSR=4326, f='geojson',
                              resultOffset=off, resultRecordCount=page, orderByFields='OBJECTID')['features']
            print(len(feats), flush=True)
        json.dump(dict(type='FeatureCollection', features=feats), open(raw + '.part', 'w')); os.replace(raw + '.part', raw)
    gpd.read_file(raw).to_parquet(C.d('fema.parquet'))
