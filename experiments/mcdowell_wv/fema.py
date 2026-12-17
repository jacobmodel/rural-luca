# FEMA USA Structures for McDowell County (FIPS 54047); street address fields are not downloaded
import json, urllib.request, urllib.parse, time
U="https://services2.arcgis.com/FiaPA4ga0iQKduv3/arcgis/rest/services/USA_Structures_View/FeatureServer/0/query"
F="BUILD_ID,OCC_CLS,PRIM_OCC,SEC_OCC,OUTBLDG,HEIGHT,SQMETERS,PROD_DATE,SOURCE,IMAGE_NAME,IMAGE_DATE,VAL_METHOD,POP_MEDIAN,CENSUSCODE"
W="FIPS='54047'"
def q(**p):
    p.update(f='json'); return json.load(urllib.request.urlopen(U+'?'+urllib.parse.urlencode(p),timeout=120))
n=q(where=W,returnCountOnly='true')['count']; print('count',n,flush=True)
feats=[]; off=0
while off<n:
    for k in range(4):
        try:
            d=json.load(urllib.request.urlopen(U+'?'+urllib.parse.urlencode(dict(where=W,outFields=F,outSR=4326,f='geojson',resultOffset=off,resultRecordCount=2000,orderByFields='OBJECTID')),timeout=180)); break
        except Exception as e: print('retry',e,flush=True); time.sleep(5)
    feats+=d['features']; off+=2000; print(len(feats),flush=True)
json.dump(dict(type='FeatureCollection',features=feats),open('data/fema/structures.geojson','w'))
