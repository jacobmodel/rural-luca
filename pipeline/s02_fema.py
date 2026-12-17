# Step 2. FEMA USA Structures (ORNL) for the county, from the public ArcGIS feature service, filtered on the
# county FIPS. Street address fields are not requested.
# out: D/fema.geojson
import json, urllib.request, urllib.parse, time
from rlconfig import load, d
C = load()
U = C.fema.query_url
F = C.fema.out_fields
W = f"FIPS='{C.FIPS}'"
def q(**p):
    p.update(f='json'); return json.load(urllib.request.urlopen(U + '?' + urllib.parse.urlencode(p), timeout=120))
n = q(where=W, returnCountOnly='true')['count']; print('count', n, flush=True)
feats = []; off = 0
while off < n:
    for k in range(4):
        try:
            dd = json.load(urllib.request.urlopen(U + '?' + urllib.parse.urlencode(dict(where=W, outFields=F, outSR=4326, f='geojson', resultOffset=off, resultRecordCount=2000, orderByFields='OBJECTID')), timeout=180)); break
        except Exception as e: print('retry', e, flush=True); time.sleep(5)
    feats += dd['features']; off += 2000; print(len(feats), flush=True)
json.dump(dict(type='FeatureCollection', features=feats), open(d(C, 'fema.geojson'), 'w'))
