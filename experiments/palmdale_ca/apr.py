"""HCD Housing Element APR Table A2 rows for given jurisdictions (no street addresses kept).
usage: python apr.py $R/work/apr_a2.csv PALMDALE 'LOS ANGELES COUNTY'
"""
import sys, json, urllib.parse, requests, pandas as pd
RID = 'fe505d9b-8c36-42ba-ba30-08bc4f34e022'
F = ['JURIS_NAME', 'YEAR', 'APN', 'PRIOR_APN', 'JURS_TRACKING_ID', 'UNIT_CAT', 'TENURE', 'ENT_APPROVE_DT1', 'NO_ENTITLEMENTS',
     'BP_ISSUE_DT1', 'NO_BUILDING_PERMITS', 'CO_ISSUE_DT1', 'NO_OTHER_FORMS_OF_READINESS', 'DEM_DES_UNITS', 'LATITUDE', 'LONGITUDE']
rows = []
for j in sys.argv[2:]:
    off = 0
    while True:
        r = requests.get('https://data.ca.gov/api/3/action/datastore_search', params=dict(resource_id=RID, filters=json.dumps({'JURIS_NAME': j}),
                         fields=','.join(F), limit=10000, offset=off), timeout=120).json()['result']
        rows += r['records']; off += len(r['records'])
        print(j, off, r.get('total'), flush=True)
        if not r['records'] or off >= r['total']: break
pd.DataFrame(rows)[F].to_csv(sys.argv[1], index=False)
