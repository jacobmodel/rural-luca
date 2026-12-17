import geopandas as gpd, pandas as pd, sys
d = sys.argv[1]
al=[]
for t in (9536,9538,9539,9540,9542):
    g=gpd.read_file(f'{d}/assigned_stops_ct{t}.geojson'); g['tract']=str(t)
    g=g[~g.StopType.isin(['Route start','Route end'])]
    al.append(g)
a=pd.concat(al, ignore_index=True)
a=gpd.GeoDataFrame(a, geometry='geometry', crs=4326)
new = a.Sequence.isna()
inh, liv = a.inhabited, a.liveable
cls = pd.Series('presumed_occupied', index=a.index)   # on list, no exception recorded
cls[(inh=='1')] = 'occupied'
cls[(inh=='2') | (liv=='2')] = 'undetermined'
cls[(inh=='0') | (liv=='0')] = 'vacant_unlivable'
a['status']=cls
a['is_new']=new
a['ptype']=a.USER_POINT.str.strip().replace('',None)
a['access_issue']=a.RouteName.str.startswith('Access issue',na=False)
keep=a[['tract','status','is_new','ptype','access_issue','geometry']].copy()
# county list points outside surveyed tracts
r=gpd.read_file(f'{d}/mcdowell_R1_R6.geojson')
tr=gpd.read_file(f'{d}/mcdowell_census_tracts.geojson')
r=gpd.sjoin(r, tr[['TRACTCE','geometry']], how='left', predicate='within')
surveyed={'953600','953800','953900','954000','954200'}
un=r[~r.TRACTCE.isin(surveyed)]
un=gpd.GeoDataFrame({'tract':un.TRACTCE.str[:4]+'.'+un.TRACTCE.str[4:],'status':'unsurveyed_list','is_new':False,
    'ptype':un.USER_POINT.str.strip(),'access_issue':False,'geometry':un.geometry.values},crs=4326)
out=pd.concat([keep,un],ignore_index=True)
out=gpd.GeoDataFrame(out,geometry='geometry',crs=4326)
out=out[out.geometry.notna() & ~out.geometry.is_empty]
out['pid']=range(len(out))
out.to_file(f'{d}/labeled_points.gpkg', driver='GPKG')
print(pd.crosstab(out.status, out.is_new, margins=True))
print(out.total_bounds)
print(tr[['TRACTCE']].T)
