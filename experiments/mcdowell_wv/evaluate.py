import sys, json, numpy as np, pandas as pd, geopandas as gpd, rasterio, shapely
from sklearn.metrics import roc_auc_score
D=sys.argv[1]
pts=gpd.read_file(f'{D}/shape/labeled_points.gpkg').to_crs(32617)
bq=pd.read_parquet(f'{D}/overture/buildings.parquet')
b=gpd.GeoDataFrame(bq.drop(columns=['geometry','sources','bbox']), geometry=shapely.from_wkb(bq.geometry), crs=4326).to_crs(32617)
b['src']=[s[0]['dataset'] if s is not None and len(s) else None for s in bq.sources]
print('building sources', b.src.value_counts().to_dict())
b['area']=b.area
b.to_file(f'{D}/overture/buildings.gpkg')
# nearest footprint
nn=gpd.sjoin_nearest(pts[['pid','geometry']], b[['geometry','area','src']], how='left', distance_col='d_bldg').drop_duplicates('pid').set_index('pid')
pts=pts.set_index('pid'); pts['d_bldg']=nn.d_bldg; pts['bldg_area']=nn.area; pts['bldg_src']=nn.src
# background points: within 150 m of roads, >100 m from any residential point and building
roads=gpd.read_file(f'{D}/shape/roads.geojson').to_crs(32617)
rng=np.random.default_rng(1)
corr=roads.buffer(150).union_all()
excl=pd.concat([pts.geometry, b.geometry.centroid]).buffer(100).union_all()
zone=corr.difference(excl)
minx,miny,maxx,maxy=zone.bounds
cand=gpd.GeoSeries(gpd.points_from_xy(rng.uniform(minx,maxx,60000),rng.uniform(miny,maxy,60000)),crs=32617)
bg=cand[cand.within(zone)].iloc[:3000]
bg=gpd.GeoDataFrame({'status':['background']*len(bg),'is_new':[False]*len(bg)},geometry=bg.values,crs=32617)
allp=pd.concat([pts.reset_index(),bg],ignore_index=True)
allp=gpd.GeoDataFrame(allp,geometry='geometry',crs=32617)
xy=[(g.x,g.y) for g in allp.geometry]
with rasterio.open(f'{D}/thermal/composite.tif') as s:
    v=np.array(list(s.sample(xy)))
allp['z_all']=v[:,0]; allp['z_cold']=v[:,2]; allp['n_cold']=v[:,3]
# 3x3 max of cold composite
with rasterio.open(f'{D}/thermal/composite.tif') as s:
    zc=s.read(3); T=s.transform
from scipy import ndimage as ndi
zmax=ndi.maximum_filter(np.nan_to_num(zc,nan=-99),3); zmax[zmax==-99]=np.nan
r,c=rasterio.transform.rowcol(T,[p[0] for p in xy],[p[1] for p in xy])
r=np.clip(r,0,zc.shape[0]-1); c=np.clip(c,0,zc.shape[1]-1)
allp['z_cold_max3']=zmax[r,c]
allp.to_file(f'{D}/eval_points.gpkg')
s=allp.status
def auc(a,bm,col):
    x=allp.loc[a|bm,col]; y=a[a|bm]; ok=x.notna()
    return round(roc_auc_score(y[ok],x[ok]),3), int(a[ok.index[ok]].sum()), int(bm[ok.index[ok]].sum())
resid=s.isin(['occupied','presumed_occupied','vacant_unlivable','undetermined','unsurveyed_list'])
occ=s.isin(['occupied','presumed_occupied']); vac=s=='vacant_unlivable'; bgm=s=='background'
new=allp.is_new.astype(bool)&~vac
summ={}
for col in ['z_all','z_cold','z_cold_max3']:
    summ[col]={'occupied_vs_vacant':auc(occ,vac,col),'confirmed_occ_vs_vacant':auc(s=='occupied',vac,col),
     'residential_vs_background':auc(resid,bgm,col),'new_vs_background':auc(new,bgm,col)}
print(json.dumps(summ,indent=1))
print(allp.groupby('status')[['z_all','z_cold','z_cold_max3']].median().round(2))
print('new units:', allp[new][['z_cold']].describe().T.round(2))
# footprints
fp=allp[allp.status!='background']
fp['has_fp_15']=fp.d_bldg<=15; fp['has_fp_30']=fp.d_bldg<=30
print(fp.groupby([fp.status, fp.is_new])[['has_fp_15','has_fp_30']].mean().round(3))
print(fp.groupby([fp.status, fp.is_new]).size())
json.dump(summ,open(f'{D}/thermal_auc.json','w'))
