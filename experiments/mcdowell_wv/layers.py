import sys, json, numpy as np, rasterio, geopandas as gpd, pandas as pd
from rasterio.warp import reproject, Resampling, transform_bounds, calculate_default_transform
from PIL import Image
D,S=sys.argv[1],sys.argv[2]
B=(-81.995,37.195,-81.300,37.552)
def to3857(src_arr, src_T, res, resampling=Resampling.bilinear, src_crs='EPSG:32617'):
    from rasterio.transform import from_origin
    l,b_,r_,t=transform_bounds('EPSG:4326','EPSG:3857',*B)
    w=int(round((r_-l)/res)); h=int(round((t-b_)/res)); T=from_origin(l,t,(r_-l)/w,(t-b_)/h)
    bands=src_arr if src_arr.ndim==3 else src_arr[None]
    out=np.full((bands.shape[0],h,w),np.nan,'float32')
    for i in range(bands.shape[0]):
        reproject(bands[i].astype('float32'),out[i],src_transform=src_T,src_crs=src_crs,dst_transform=T,dst_crs='EPSG:3857',resampling=resampling,src_nodata=np.nan,dst_nodata=np.nan)
    return out
meta={}
def bounds_ll(): return [[B[1],B[0]],[B[3],B[2]]]
# hillshade
with rasterio.open(f'{D}/thermal/terrain.tif') as s: dem=s.read(1); T30=s.transform
gy,gx=np.gradient(dem,30); slope=np.arctan(np.hypot(gx,gy)); asp=np.arctan2(-gx,gy)
az,alt=np.radians(315),np.radians(45)
hs=np.cos(alt)*np.cos(slope)+np.sin(alt)*np.sin(slope)*np.cos(az-asp)
h=to3857(hs,T30,25)[0]
g=np.clip((np.nan_to_num(h,nan=0.7)*0.8+0.2)*255,0,255).astype('uint8')
Image.fromarray(g).save(f'{S}/img/hillshade.jpg',quality=80)
# thermal composites (diverging, alpha)
def ramp(z,lim=2.0):
    t=np.clip(z/lim,-1,1); a=np.isfinite(z)
    lo=np.array([33,102,172]); mid=np.array([247,247,247]); hi=np.array([202,0,32])
    tt=np.nan_to_num(t)[...,None]
    rgb=np.where(tt<0, mid+(lo-mid)*(-tt), mid+(hi-mid)*tt)
    alpha=np.where(a, np.clip(np.abs(np.nan_to_num(t))*255*1.2+40,0,235),0)
    return np.dstack([rgb,alpha]).astype('uint8')
with rasterio.open(f'{D}/thermal/composite.tif') as s: c=s.read(); T=s.transform
for i,name in [(0,'thermal_all'),(2,'thermal_cold')]:
    z=to3857(c[i],T,30)[0]; Image.fromarray(ramp(z),'RGBA').save(f'{S}/img/{name}.webp',quality=80,method=6)
# sentinel-2 Dec 16 true color
with rasterio.open(f'{D}/s2/S2C_17SMB_20251216_0_L2A.tif') as s: a=s.read([3,2,1]); T10=s.transform
rgb=to3857(a,T10,15)
v=np.clip(np.nan_to_num(rgb)/0.35,0,1)**(1/1.6)
Image.fromarray((np.moveaxis(v,0,-1)*255).astype('uint8')).save(f'{S}/img/s2_20251216.jpg',quality=78)
meta['bounds']=bounds_ll()
# vectors
p=gpd.read_file(f'{D}/eval_points.gpkg')
p=p[p.status!='background'].to_crs(4326)
codes={'occupied':0,'presumed_occupied':1,'undetermined':2,'vacant_unlivable':3,'unsurveyed_list':4}
chips=pd.read_csv(f'{D}/chip_targets.csv')
def r(v,n=2): return None if v is None or not np.isfinite(v) else round(float(v),n)
pts=[[round(g.x,5),round(g.y,5),codes[s],int(bool(n)),r(za),r(zc),r(m),r(d,0), str(t) if t is not None else '']
     for g,s,n,za,zc,m,d,t in zip(p.geometry,p.status,p.is_new,p.z_all,p.z_cold,p.melt_20251216,p.d_bldg,p.tract)]
# key for chip lookups: index of point in this list -> chip key 'p<pid>'
pid=p.pid.astype(int).values
json.dump({'cols':['lon','lat','status','new','z_all','z_cold','snow_contrast','d_fp','tract'],'pid':pid.tolist(),'rows':pts},open(f'{S}/data/points.json','w'),separators=(',',':'))
b=gpd.read_file(f'{D}/overture/buildings.gpkg')
bs=gpd.read_file(f'{D}/overture/buildings_surveyed.gpkg')[['id','d_listed','d_abs','d_new']]
b=b.merge(bs,on='id',how='left')
b['flag']=np.select([b.d_listed.isna(), (b.area>=40)&(b.d_listed>30)&(b.d_new<=30), (b.area>=40)&(b.d_listed>30)],[0,3,2],1)  # 0 outside survey,1 near listed/small,2 orphan,3 orphan matched new
b=b.to_crs(4326)
okey=dict(zip(chips.bid.dropna(),chips.key[chips.bid.notna()]))
fps=[]
for g,f,src,area,i in zip(b.geometry.simplify(0.000005),b.flag,b.src,b.area,b.id):
    gg=g if g.geom_type=='Polygon' else max(g.geoms,key=lambda q:q.area)
    fps.append([[ [round(x,6),round(y,6)] for x,y in gg.exterior.coords], int(f), 0 if src=='Microsoft ML Buildings' else 1, okey.get(i,'')])
json.dump(fps,open(f'{S}/data/footprints.json','w'),separators=(',',':'))
roads=gpd.read_file(f'{D}/shape/roads.geojson').to_crs(32617).simplify(5).to_crs(4326)
rl=[]
for g in roads:
    for ln in (g.geoms if g.geom_type.startswith('Multi') else [g]):
        rl.append([[round(x,5),round(y,5)] for x,y in ln.coords])
json.dump(rl,open(f'{S}/data/roads.json','w'),separators=(',',':'))
tr=gpd.read_file(f'{D}/shape/mcdowell_census_tracts.geojson').to_crs(32617).simplify(20).to_crs(4326)
trf=gpd.read_file(f'{D}/shape/mcdowell_census_tracts.geojson')
json.dump([{'name':n,'surveyed':n in ('953600','953800','953900','954000','954200'),'rings':[[ [round(x,5),round(y,5)] for x,y in (gg.exterior.coords)] for gg in (g.geoms if g.geom_type=='MultiPolygon' else [g])]} for n,g in zip(trf.TRACTCE,tr)],open(f'{S}/data/tracts.json','w'),separators=(',',':'))
json.dump(meta,open(f'{S}/data/meta.json','w'))
print('ok', len(pts), len(fps), len(rl))
