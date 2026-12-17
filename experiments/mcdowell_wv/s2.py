import sys, numpy as np, rasterio
from rasterio.vrt import WarpedVRT
from rasterio.enums import Resampling
from pystac_client import Client
sys.path.insert(0, sys.argv[1]); from common import grid, CRS, save
out=sys.argv[2]
T,W,H=grid(10)
c=Client.open("https://earth-search.aws.element84.com/v1")
for iid in sys.argv[3:]:
    it=c.get_collection('sentinel-2-l2a').get_item(iid)
    arr=[]
    for b in ['blue','green','red','nir','swir16','scl']:
        rs=Resampling.nearest if b=='scl' else Resampling.bilinear
        with rasterio.open(it.assets[b].href) as s, WarpedVRT(s,crs=CRS,transform=T,width=W,height=H,resampling=rs) as v:
            x=v.read(1).astype('float32')
        if b!='scl': x=np.where(x>0,x/10000,np.nan)  # earth-search DNs here are already harmonized (offset metadata gives negative forest reflectance)
        arr.append(x)
    save(f"{out}/{iid}.tif", np.stack(arr), T)
    scl=arr[-1]; print(iid, 'snow frac', np.mean(scl==11).round(3), 'cloud frac', np.mean(np.isin(scl,[8,9,10])).round(3), flush=True)
