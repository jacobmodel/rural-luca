import sys, numpy as np, rasterio, json
from rasterio.warp import reproject, Resampling
from rasterio.vrt import WarpedVRT
from pystac_client import Client
import planetary_computer as pc
sys.path.insert(0, sys.argv[1]); from common import grid, CRS, save, BBOX
out=sys.argv[2]
T,W,H=grid(30)
cat=Client.open("https://planetarycomputer.microsoft.com/api/stac/v1", modifier=pc.sign_inplace)
items=list(cat.search(collections=["landsat-c2-l2"], bbox=list(BBOX), datetime="2025-11-01/2026-03-31",
     query={"platform":{"in":["landsat-8","landsat-9"]},"eo:cloud_cover":{"lt":90}}).items())
items.sort(key=lambda i:i.datetime)
def read(href, resampling):
    with rasterio.open(href) as src, WarpedVRT(src, crs=CRS, transform=T, width=W, height=H, resampling=resampling) as v:
        return v.read(1)
meta=[]
for it in items:
    qa=read(it.assets['qa_pixel'].href, Resampling.nearest).astype(np.uint16)
    fill=(qa&1)>0
    cloud=((qa>>1)&1)|((qa>>3)&1)|((qa>>4)&1)
    snow=(qa>>5)&1
    valid=(~fill)
    clear=valid&(cloud==0)
    frac=clear.sum()/max(valid.sum(),1); cov=valid.mean()
    print(it.id, 'coverage %.2f clear %.2f snow %.2f'%(cov,frac,(snow[valid]).mean()), flush=True)
    if cov<0.5 or frac<0.6: continue
    st=read(it.assets['lwir11'].href, Resampling.bilinear).astype('float32')
    lst=np.where(clear&(st>0), st*0.00341802+149.0-273.15, np.nan)
    bands={}
    for b in ['red','nir08','swir16','green']:
        x=read(it.assets[b].href, Resampling.bilinear).astype('float32')
        bands[b]=np.where(x>0, x*0.0000275-0.2, np.nan)
    p=it.properties
    save(f"{out}/{it.id}.tif", np.stack([lst,bands['red'],bands['nir08'],bands['swir16'],bands['green'],snow.astype('float32')]), T)
    meta.append(dict(id=it.id, date=p['datetime'], sun_el=p['view:sun_elevation'], sun_az=p['view:sun_azimuth'], clear=float(frac), snow=float(snow[clear].mean())))
json.dump(meta, open(f"{out}/scenes.json","w"), indent=1)
print(len(meta),'scenes kept')
