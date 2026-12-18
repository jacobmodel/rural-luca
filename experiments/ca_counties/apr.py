"""HCD Housing Element Annual Progress Report, Table A2 rows for given jurisdictions (no street addresses or
project names kept). Writes $R/work/apr_a2.csv.
usage: R=out/marin_ca python apr.py 'MARIN COUNTY'"""
import json, os, sys
import pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import p, get

RID = 'fe505d9b-8c36-42ba-ba30-08bc4f34e022'
F = ['JURIS_NAME', 'YEAR', 'APN', 'PRIOR_APN', 'JURS_TRACKING_ID', 'UNIT_CAT', 'TENURE', 'ENT_APPROVE_DT1', 'NO_ENTITLEMENTS',
     'BP_ISSUE_DT1', 'NO_BUILDING_PERMITS', 'CO_ISSUE_DT1', 'NO_OTHER_FORMS_OF_READINESS', 'DEM_DES_UNITS', 'LATITUDE', 'LONGITUDE']
rows = []
for j in sys.argv[1:]:
    off = 0
    while True:
        r = get('https://data.ca.gov/api/3/action/datastore_search', dict(resource_id=RID, filters=json.dumps({'JURIS_NAME': j}),
                                                                          fields=','.join(F), limit=10000, offset=off))['result']
        rows += r['records']; off += len(r['records'])
        if not r['records'] or off >= r['total']: break
    print(j, off, flush=True)
pd.DataFrame(rows)[F].to_csv(p('work', 'apr_a2.csv'), index=False)
