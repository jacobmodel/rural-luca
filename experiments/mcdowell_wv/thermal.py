import sys, json, numpy as np, rasterio
from rasterio.warp import reproject, Resampling
from scipy import ndimage as ndi
from sklearn.ensemble import HistGradientBoostingRegressor
sys.path.insert(0, sys.argv[1]); from common import grid, CRS, save
ld, demf, out = sys.argv[2], sys.argv[3], sys.argv[4]
T,W,H=grid(30)
dem=np.full((H,W),np.nan,'float32')
with rasterio.open(demf) as s:
    reproject(rasterio.band(s,1), dem, dst_transform=T, dst_crs=CRS, resampling=Resampling.bilinear)
gy,gx=np.gradient(dem,30)
slope=np.arctan(np.hypot(gx,gy)); aspect=np.arctan2(-gx,gy)  # radians, 0=north
def tpi(r):
    k=np.ones((2*r+1,2*r+1)); k/=k.sum()
    return dem-ndi.convolve(np.nan_to_num(dem,nan=np.nanmean(dem)),k,mode='nearest')
tpi300=tpi(10); tpi900=tpi(30)
save(f"{out}/terrain.tif", np.stack([dem,slope,tpi300,tpi900]), T)
scenes=json.load(open(f"{ld}/scenes.json"))
Z=[]; names=[]
for sc in scenes:
    with rasterio.open(f"{ld}/{sc['id']}.tif") as s: a=s.read()
    lst,red,nir,sw,gr,snow=a
    zen=np.radians(90-sc['sun_el']); az=np.radians(sc['sun_az'])
    cosi=np.cos(zen)*np.cos(slope)+np.sin(zen)*np.sin(slope)*np.cos(az-aspect)
    ndvi=(nir-red)/(nir+red); ndsi=(gr-sw)/(gr+sw)
    X=np.stack([dem,cosi,slope,tpi300,tpi900,ndvi,ndsi],-1)
    m=np.isfinite(lst)&np.all(np.isfinite(X),-1)
    idx=np.flatnonzero(m.ravel()); rng=np.random.default_rng(0)
    tr=rng.choice(idx,min(150000,len(idx)),replace=False)
    Xf=X.reshape(-1,X.shape[-1]); y=lst.ravel()
    mdl=HistGradientBoostingRegressor(max_iter=200,max_depth=6,learning_rate=0.1).fit(Xf[tr],y[tr])
    pred=np.full(lst.size,np.nan,'float32'); pred[idx]=mdl.predict(Xf[idx])
    res=(lst.ravel()-pred).reshape(lst.shape)
    sd=np.nanstd(res); z=res/sd
    print(sc['date'][:10], 'LST mean %.1fC sd %.2f  resid sd %.2f  R2 %.2f'%(np.nanmean(lst),np.nanstd(lst),sd,1-sd**2/np.nanvar(lst)), flush=True)
    save(f"{out}/resid_{sc['date'][:10]}.tif", np.stack([lst,res,z]), T)
    Z.append(z); names.append(sc['date'][:10])
Z=np.stack(Z)
cold=np.array([n[5:7] in ('12','01','02') for n in names])
def comp(sel):
    zz=Z[sel]; n=np.isfinite(zz).sum(0)
    return np.where(n>0,np.nanmean(zz,0),np.nan), n
za,na=comp(np.ones(len(names),bool)); zc,nc=comp(cold)
save(f"{out}/composite.tif", np.stack([za,na.astype('float32'),zc,nc.astype('float32')]), T)
json.dump(names,open(f"{out}/composite_dates.json","w"))
