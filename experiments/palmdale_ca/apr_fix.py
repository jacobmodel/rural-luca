"""Clean the APR Table A2 rows: where a row's APN is not a pilot-area parcel but its point lies in one, the APN becomes
that parcel's AIN (reported APNs are often missing, placeholders or another parcel); placeholders (NULL, N/A, n/a) become blank.
usage: R=out/palmdale_ca python apr_fix.py $R/work/apr_a2.csv $R/work/apr_a2_fixed.csv"""
import os, re, sys
import pandas as pd, geopandas as gpd
R = os.environ.get('R', 'out/palmdale_ca')
src, out = sys.argv[1:3]
A = pd.read_csv(src, dtype=str, keep_default_na=False)
P = gpd.read_parquet(R + '/data/parcels.parquet')[['AIN', 'geometry']].to_crs(4326)
pt = gpd.GeoDataFrame(geometry=gpd.points_from_xy(pd.to_numeric(A.LONGITUDE, errors='coerce'), pd.to_numeric(A.LATITUDE, errors='coerce')), crs=4326)
j = gpd.sjoin(pt, P, how='left', predicate='within'); j = j[~j.index.duplicated()]
A = A.replace({'NULL': '', 'N/A': '', 'n/a': ''})
fix = j.AIN.notna().values & ~A.APN.map(lambda s: re.sub(r'\D', '', s)).isin(set(P.AIN.astype(str))).values
A.loc[fix, 'APN'] = j.AIN.values[fix].astype(str)
A.to_csv(out, index=False)
print(len(A), 'rows,', int(fix.sum()), 'APNs taken from the parcel under the point')
