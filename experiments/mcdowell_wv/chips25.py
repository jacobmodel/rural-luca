import os, numpy as np, pandas as pd, rasterio
from rasterio.windows import from_bounds
from rasterio.enums import Resampling
from PIL import Image
from pystac_client import Client
import planetary_computer as pc
from shapely.geometry import shape, Point
from pyproj import Transformer
from concurrent.futures import ThreadPoolExecutor
H=25; S=160; out='work/chips/n25'
t=pd.concat([pd.read_csv('data/chip_targets.csv')[['key','x','y']], pd.read_csv('data/chip_targets_lidar.csv')[['key','x','y']]])
c=Client.open("https://planetarycomputer.microsoft.com/api/stac/v1",modifier=pc.sign_inplace)
its=list(c.search(collections=["naip"],bbox=[-81.995,37.195,-81.30,37.552],query={"naip:year":{"eq":"2025"},"naip:state":{"eq":"va"}}).items())
geoms=[shape(i.geometry) for i in its]
tf=Transformer.from_crs(32617,4326,always_xy=True)
jobs={}
for k,x,y in t.itertuples(index=False):
    lon,lat=tf.transform(x,y); p=Point(lon,lat).buffer(0.0004)
    for i,g in enumerate(geoms):
        if g.contains(p): jobs.setdefault(i,[]).append((k,x,y)); break
print('targets',len(t),'in 2025 coverage',sum(len(v) for v in jobs.values()),flush=True)
def run(i):
    n=0
    with rasterio.Env(GDAL_HTTP_MULTIRANGE='YES',GDAL_DISABLE_READDIR_ON_OPEN='EMPTY_DIR'):
        with rasterio.open(its[i].assets['image'].href) as s:
            t2=Transformer.from_crs(32617,s.crs,always_xy=True)
            for k,x,y in jobs[i]:
                f=f'{out}/{k}.jpg'
                if os.path.exists(f): continue
                cx,cy=t2.transform(x,y); w=from_bounds(cx-H,cy-H,cx+H,cy+H,s.transform)
                a=s.read([1,2,3],window=w,out_shape=(3,S,S),resampling=Resampling.bilinear,boundless=True)
                if a.max()==0: continue
                Image.fromarray(np.moveaxis(a,0,-1)).save(f,quality=82); n+=1
    return n
with ThreadPoolExecutor(4) as ex: print('chips',sum(ex.map(run,list(jobs))))
