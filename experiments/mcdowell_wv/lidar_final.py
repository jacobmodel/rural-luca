# turns lidar_buildings.gpkg (from lidar_eval.py) into map layers, chip targets and stats
import json, glob, numpy as np, pandas as pd, geopandas as gpd
from shapely.geometry import box, Polygon
D='data'; S='site'
L=gpd.read_file(f'{D}/lidar_buildings.gpkg')            # EPSG:32617: area,height,lid,in_fp
T=json.load(open(f'{D}/lidar_tiles.json')); done=[json.loads(l)['t'] for f in glob.glob(f'{D}/lidar_w*.jsonl') for l in open(f)]
dz=gpd.GeoSeries([box(*T[i]) for i in done],crs=3857).union_all()
zone=gpd.GeoSeries([gpd.read_file(f'{D}/lidar_zone.gpkg').union_all().intersection(dz)],crs=3857).to_crs(32617).union_all()
p=gpd.read_file(f'{D}/eval_points.gpkg')
listed=p[(p.status!='background')&(~p.is_new.astype(bool))]; new=p[p.is_new.astype(bool)]
def dist(src,pts):
    j=gpd.sjoin_nearest(src[['geometry']],pts[['geometry']],how='left',distance_col='d')
    return j.groupby(level=0).d.min().reindex(src.index)
L['d_listed']=dist(L,listed); L['d_new']=dist(L,new)
big=L.area>=40; orph=big&(L.d_listed>30)&~L.in_fp
L['kind']=np.select([L.in_fp, orph&(L.d_new<=30), orph],[0,3,2],1)
print(L.kind.value_counts().to_dict())
# chip targets for lidar-only candidates
cc=L.geometry.centroid; L['key']=['l%d_%d'%(x,y) for x,y in zip(cc.x,cc.y)]
c=cc[L.kind>=2]
pd.DataFrame(dict(key=L.key[L.kind>=2],x=c.x,y=c.y)).to_csv(f'{D}/chip_targets_lidar.csv',index=False)
# lidar layer
L4=L.copy(); L4['geometry']=L.geometry.simplify(0.6).to_crs(4326)
out=[]
for g,k,h,i in zip(L4.geometry,L4.kind,L4.height,L4.key):
    if g.geom_type!='Polygon': g=max(g.geoms,key=lambda x:x.area)
    out.append([[[round(x,6),round(y,6)] for x,y in g.exterior.coords],int(k),round(float(h),1),i if k>=2 else 0])
json.dump(out,open(f'{S}/data/lidar.json','w'),separators=(',',':'))
# footprints: seen by 2019 lidar? (null outside processed zone)
F=json.load(open(f'{S}/data/footprints.json'))
fg=gpd.GeoDataFrame(geometry=[Polygon([tuple(c) for c in f[0]]) for f in F],crs=4326).to_crs(32617)
inz=fg.intersects(zone).values
hit=gpd.sjoin(fg,gpd.GeoDataFrame(geometry=L.buffer(2),crs=32617),predicate='intersects').index.unique()
seen=np.isin(np.arange(len(fg)),hit)
for f,z,s_ in zip(F,inz,seen): f[4:]=[None if not z else int(s_)]
json.dump(F,open(f'{S}/data/footprints.json','w'),separators=(',',':'))
fg['seen']=seen; fg['inz']=inz; fg['flag']=[f[1] for f in F]
# point-level lidar distance
P=json.load(open(f'{S}/data/points.json'))
pz=p[p.within(zone)&(p.status!='background')]
dl=dist(pz,L).round(0); dmap=dict(zip(pz.pid,dl))
for r,pid in zip(P['rows'],P['pid']):
    v=dmap.get(pid); r[9:]=[None if v is None or not np.isfinite(v) else int(v)]
json.dump(P,open(f'{S}/data/points.json','w'),separators=(',',':'))
# change since 2019: for points whose nearest footprint is within 15 m, is that footprint seen by lidar?
fz=fg[fg.inz].reset_index(drop=True)
pts=pz[pz.status!='background'].copy()
j=gpd.sjoin_nearest(pts[['geometry']],fz[['seen','geometry']],how='left',max_distance=15,distance_col='d')
j=j[~j.index.duplicated()]
pts['fp_seen']=j.seen.reindex(pts.index)
nw=pts.is_new.astype(bool)
grp={'new':nw&(pts.status!='vacant_unlivable'),'listed_ok':~nw&pts.status.isin(['occupied','presumed_occupied']),'listed_vac':~nw&(pts.status=='vacant_unlivable')}
chg={k:dict(n_with_fp=int(pts.fp_seen[m].notna().sum()),not_in_lidar=round(float(1-pts.fp_seen[m].dropna().astype(bool).mean()),3)) for k,m in grp.items()}
# demolition flag: listed surveyed points with no structure (lidar or footprint) within 30 m
pts['dl']=dl.reindex(pts.index)
sv=~nw&pts.status.isin(['occupied','presumed_occupied','vacant_unlivable','undetermined'])
none=sv&~(pts.dl<=30)&~(pts.d_bldg<=30)
dem=dict(n_listed=int(sv.sum()),n_no_structure=int(none.sum()),vac_rate_no_structure=round(float((pts.status[none]=='vacant_unlivable').mean()),3),
         vac_rate_all=round(float((pts.status[sv]=='vacant_unlivable').mean()),3),
         share_of_vacant_flagged=round(float(none[sv&(pts.status=='vacant_unlivable')].mean()),3))
st=json.load(open(f'{D}/lidar_stats.json'))
st.update(change=chg, demolition=dem, tiles_done=len(done), tiles_total=len(T), kinds={str(k):int(v) for k,v in L.kind.value_counts().items()})
Sx=json.load(open(f'{S}/data/stats.json')); Sx['lidar']=st; json.dump(Sx,open(f'{S}/data/stats.json','w'),indent=1)
print(json.dumps({k:st[k] for k in ['change','demolition','kinds','search','n_lidar','n_lidar_only','fp_seen','new_lidar_only','new_neither','new_in_zone']},indent=1))
