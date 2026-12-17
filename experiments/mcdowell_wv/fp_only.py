# footprints vs field homes, and what 2019 lidar adds beyond the footprints
# writes site/data/homes.json, site/data/lidar_only.json, site/data/fpl.json (stats)
import json, glob, numpy as np, pandas as pd, geopandas as gpd
from shapely.geometry import box
D='data'; S='site'; R=30
L=gpd.read_file(f'{D}/lidar_buildings.gpkg')                     # EPSG:32617
T=json.load(open(f'{D}/lidar_tiles.json')); done=[json.loads(l)['t'] for f in glob.glob(f'{D}/lidar_w*.jsonl') for l in open(f)]
dz=gpd.GeoSeries([box(*T[i]) for i in done],crs=3857).union_all()
zone=gpd.GeoSeries([gpd.read_file(f'{D}/lidar_zone.gpkg').union_all().intersection(dz)],crs=3857).to_crs(32617).union_all()
p=gpd.read_file(f'{D}/eval_points.gpkg')
H=p[p.status.isin(['occupied','presumed_occupied','undetermined','vacant_unlivable'])&p.within(zone)].copy()
nw=H.is_new.astype(bool); vac=H.status=='vacant_unlivable'
H['grp']=np.select([nw&~vac,~nw&H.status.isin(['occupied','presumed_occupied']),~nw&(H.status=='undetermined'),vac],[0,1,2,3],-1)
H=H[H.grp>=0]
LO=L[~L.in_fp.astype(bool)].copy()                               # lidar roofs not in any footprint
def nearest(src,dst):
    j=gpd.sjoin_nearest(src[['geometry']],dst[['geometry']],how='left',distance_col='d')
    return j.groupby(level=0).d.min().reindex(src.index)
H['d_fp']=H.d_bldg
H['d_lo']=nearest(H,LO); H['d_li']=nearest(H,L)
H['cat']=np.select([H.d_fp<=R, H.d_lo<=R],[0,1],2)              # 0 footprint, 1 only lidar, 2 neither
# lidar-only roofs: who is within 30 m?
live=H[H.grp<=2]; missed=live[live.cat>0]
def any_within(src,pts):
    j=gpd.sjoin(src[['geometry']],gpd.GeoDataFrame(geometry=pts.buffer(R),crs=pts.crs),predicate='intersects')
    return np.isin(src.index,j.index)
LO['near_missed']=any_within(LO,missed); LO['near_live']=any_within(LO,live); LO['near_vac']=any_within(LO,H[H.grp==3])
LO['near_new_missed']=any_within(LO,missed[missed.grp==0])
import shapely
_r=pd.read_parquet(f'{D}/overture/rail.parquet'); rail=gpd.GeoSeries(shapely.from_wkb(_r.geometry),crs=4326).to_crs(32617).buffer(6).union_all()
LO['rail']=LO.intersects(rail)                                   # on a mapped rail line: parked rail cars
LO['cat']=np.select([LO.near_missed,LO.near_live,LO.near_vac],[0,1,2],3)  # 0 finds missed home, 1 extra roof at found home, 2 vacant home only, 3 no home
# stats
G=['New units the field team added','Listed homes, occupied or no problem noted','Listed homes, undetermined','Vacant or unlivable (listed and new)']
homes=[dict(group=g,n=int((H.grp==i).sum()),**{k:int(((H.grp==i)&(H.cat==c)).sum()) for c,k in enumerate(['fp','lidar','neither'])}) for i,g in enumerate(G)]
for i,h in enumerate(homes):
    m=H.grp==i; h['fp_and_li']=int((m&(H.cat==0)&(H.d_li<=R)).sum()); h['missed_fp60']=int((m&(H.cat>0)&(H.d_fp<=60)).sum()); h['missed_fp100']=int((m&(H.cat>0)&(H.d_fp<=100)).sum())
LC=['Finds a home the footprints missed','Extra roof at a home the footprints already found','Only near a vacant or unlivable home','No home within 30 m']
def rows(m): return [dict(cat=LC[c],n=int((m&(LO.cat==c)).sum()),rail=int((m&(LO.cat==c)&LO.rail).sum())) for c in range(4)]
big=LO.area>=40
lo=dict(n=len(LO),n_all=len(L),cats=rows(LO.index==LO.index),cats_big=rows(big),n_big=int(big.sum()),
        new_found=int(((missed.grp==0)&(missed.cat==1)).sum()),
        roofs_for_new=int((LO.near_new_missed).sum()),
        height_med={LC[c]:round(float(LO.height[LO.cat==c].median()),1) for c in range(4)},
        area_med={LC[c]:round(float(LO.area[LO.cat==c].median()),0) for c in range(4)})
# lidar misses: footprints near homes that lidar did not see
fp_seen_share=json.load(open(f'{S}/data/stats.json'))['lidar']['fp_seen']
st=dict(R=R,homes=homes,lidar_only=lo,fp_seen=fp_seen_share,n_homes=len(H))
json.dump(st,open(f'{S}/data/fpl.json','w'),indent=1)
print(json.dumps(st,indent=1))
# map layers
H4=H.to_crs(4326); P=json.load(open('work/points_base.json')); idx={pid:i for i,pid in enumerate(P['pid'])}
rows_=[]
for (_,h),g in zip(H4.iterrows(),H4.geometry):
    rows_.append([round(g.x,5),round(g.y,5),int(h['grp']),int(h['cat']),int(round(h.d_fp)) if np.isfinite(h.d_fp) else None,
                  int(round(h.d_li)) if np.isfinite(h.d_li) else None,str(h.tract),int(h.pid)])
json.dump(rows_,open(f'{S}/data/homes.json','w'),separators=(',',':'))
cc=LO.geometry.centroid; LO['key']=['l%d_%d'%(x,y) for x,y in zip(cc.x,cc.y)]
L4=LO.copy(); L4['geometry']=LO.geometry.simplify(0.6).to_crs(4326)
out=[]
for g,k,h,a,key,rl in zip(L4.geometry,L4['cat'],L4.height,LO.area,L4.key,LO.rail):
    if g.geom_type!='Polygon': g=max(g.geoms,key=lambda x:x.area)
    out.append([[[round(x,6),round(y,6)] for x,y in g.exterior.coords],int(k),round(float(h),1),int(round(a)),key,int(rl)])
json.dump(out,open(f'{S}/data/lidar_only.json','w'),separators=(',',':'))
# chip targets missing so far
ch=json.load(open(f'{S}/data/chips.json'))
need=LO[[not (k+'|n24' in ch) for k in LO.key]]
pd.DataFrame(dict(key=need.key,x=need.geometry.centroid.x,y=need.geometry.centroid.y)).to_csv('work/chip_targets_lo.csv',index=False)
mh=H[(H.cat>0)&(~H.is_new.astype(bool))]
pd.DataFrame(dict(key=['p%d'%i for i in mh.pid],x=mh.geometry.x,y=mh.geometry.y)).to_csv('work/chip_targets_mh.csv',index=False)
print('chips needed: lidar-only',len(need),'missed listed homes',len(mh))
# search lists for unlisted units (no county address point within 30 m), from lidar_final kinds and lidar_stats
ls=json.load(open(f'{S}/data/stats.json'))['lidar']
st['search']=dict(fp=dict(candidates=ls['search']['MS/OSM footprints']['candidates'],hit_rate=ls['search']['MS/OSM footprints']['hit_rate']),
                  lo=dict(candidates=ls['kinds']['2']+ls['kinds']['3'],hits=ls['kinds']['3']))
json.dump(st,open(f'{S}/data/fpl.json','w'),indent=1)
