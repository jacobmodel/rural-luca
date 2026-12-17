import sys, json, numpy as np, rasterio, geopandas as gpd
from rasterio.warp import reproject, Resampling
from scipy import ndimage as ndi
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.metrics import roc_auc_score
sys.path.insert(0, sys.argv[1]); from common import grid, CRS, save
ed, demf, D = sys.argv[2], sys.argv[3], sys.argv[4]
T,W,H=grid(70)
dem=np.full((H,W),np.nan,'float32')
with rasterio.open(demf) as s: reproject(rasterio.band(s,1),dem,dst_transform=T,dst_crs=CRS,resampling=Resampling.average)
gy,gx=np.gradient(dem,70); slope=np.arctan(np.hypot(gx,gy)); aspect=np.arctan2(-gx,gy)
def tpi(r):
    k=np.ones((2*r+1,2*r+1)); k/=k.sum(); return dem-ndi.convolve(dem,k,mode='nearest')
t1,t2=tpi(3),tpi(10)
scenes=json.load(open(f'{ed}/scenes.json'))
p=gpd.read_file(f'{D}/eval_points.gpkg'); xy=[(g.x,g.y) for g in p.geometry]; s=p.status
occ=s.isin(['occupied','presumed_occupied']); vac=s=='vacant_unlivable'; bg=s=='background'
res=s.isin(['occupied','presumed_occupied','vacant_unlivable','undetermined','unsurveyed_list']); new=p.is_new.astype(bool)&~vac
r_,c_=rasterio.transform.rowcol(T,p.geometry.x,p.geometry.y); r_=np.clip(r_,0,H-1); c_=np.clip(c_,0,W-1)
def auc(a,b,x):
    m=(a|b)&np.isfinite(x)
    return round(roc_auc_score(a[m],x[m]),3) if a[m].sum()>=20 and b[m].sum()>=20 else None
rows=[]; Zn=[]; Zd=[]; names=[]
for sc in scenes:
    with rasterio.open(f"{ed}/{sc['id']}.tif") as f: lst,vz=f.read()
    X=[dem,slope,np.cos(aspect),np.sin(aspect),t1,t2,vz]
    X=np.stack(X,-1); m=np.isfinite(lst)&np.all(np.isfinite(X),-1)
    idx=np.flatnonzero(m.ravel())
    if len(idx)<5000: continue
    Xf=X.reshape(-1,X.shape[-1]); y=lst.ravel()
    mdl=HistGradientBoostingRegressor(max_iter=150,max_depth=5).fit(Xf[idx],y[idx])
    pred=np.full(lst.size,np.nan,'float32'); pred[idx]=mdl.predict(Xf[idx])
    rz=(y-pred).reshape(lst.shape); z=rz/np.nanstd(rz)
    v=z[r_,c_]; dt=sc['utc'][:16]
    loc_h=(int(dt[11:13])-5)%24
    rows.append(dict(time=dt, local_hour=loc_h, night=sc['night'], lst=round(float(np.nanmean(lst[r_,c_][res.values])),1),
        occ_vac=auc(occ,vac,v), res_bg=auc(res,bg,v), new_bg=auc(new,bg,v), n_occ=int((occ&np.isfinite(v)).sum())))
    print(rows[-1],flush=True)
    (Zn if sc['night'] else Zd).append(z)
def comp(L):
    Z=np.stack(L); n=np.isfinite(Z).sum(0)
    with np.errstate(all='ignore'): return np.where(n>0,np.nanmean(Z,0),np.nan), n
zn,nn=comp(Zn); zd,nd=comp(Zd)
save(f'{D}/thermal/eco_composite.tif', np.stack([zn,nn.astype('float32'),zd,nd.astype('float32')]), T)
summ={}
for nm,z in [('night',zn),('day',zd)]:
    v=z[r_,c_]; p[f'eco_{nm}']=v
    zmax=ndi.maximum_filter(np.nan_to_num(z,nan=-99),3); zmax[zmax==-99]=np.nan; vm=zmax[r_,c_]
    summ[nm]=dict(occ_vac=auc(occ,vac,v), confocc_vac=auc(s=='occupied',vac,v), res_bg=auc(res,bg,v), new_bg=auc(new,bg,v),
                  occ_vac_max3=auc(occ,vac,vm), res_bg_max3=auc(res,bg,vm), n_scenes=len(Zn if nm=='night' else Zd))
print(json.dumps(summ,indent=1))
# does night heat help rank unaddressed footprints?
b=gpd.read_file(f'{D}/overture/buildings_surveyed.gpkg'); o=b[(b.area>=40)&(b.d_listed>30)]
cc=o.geometry.centroid; rr,cc2=rasterio.transform.rowcol(T,cc.x,cc.y)
vo=zn[np.clip(rr,0,H-1),np.clip(cc2,0,W-1)]; y=(o.d_new<=30).values; m=np.isfinite(vo)
summ['night_rank_orphans']=round(roc_auc_score(y[m],vo[m]),3)
print('orphan ranking by night anomaly AUC', summ['night_rank_orphans'], int(y[m].sum()), int(m.sum()))
p.to_file(f'{D}/eval_points.gpkg')
json.dump(dict(scenes=rows,summary=summ),open(f'{D}/eco_auc.json','w'),indent=1)
