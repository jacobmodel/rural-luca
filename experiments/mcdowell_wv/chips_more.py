# chips for missed homes and lidar-only roofs: NAIP 2024 (WV GIS), 2025 VA spring and Dec 2018 leaf-off (Planetary Computer)
import os, sys, time, urllib.request, numpy as np, pandas as pd, rasterio
from concurrent.futures import ThreadPoolExecutor
from rasterio.windows import from_bounds
from rasterio.enums import Resampling
from PIL import Image
from pystac_client import Client
import planetary_computer as pc
from shapely.geometry import shape, Point
from pyproj import Transformer
t=pd.concat([pd.read_csv(f) for f in sys.argv[1:]]).drop_duplicates('key')
O='work/chips'; [os.makedirs(f'{O}/{y}',exist_ok=True) for y in ['n24','n25','n18']]
U="https://services.wvgis.wvu.edu/arcgis/rest/services/Imagery_BaseMaps_EarthCover/wv_imagery_NAIP_2024_60cm/MapServer/export"
def get24(r):
    k,x,y=r; f=f"{O}/n24/{k}.jpg"
    if os.path.exists(f): return
    url=f"{U}?bbox={x-60},{y-60},{x+60},{y+60}&bboxSR=32617&imageSR=32617&size=160,160&format=jpg&f=image"
    for i in range(4):
        try:
            d=urllib.request.urlopen(url,timeout=60).read()
            if d[:2]==b'\xff\xd8': open(f,'wb').write(d); return
        except Exception: pass
        time.sleep(2*(i+1))
T=list(t[['key','x','y']].itertuples(index=False,name=None))
with ThreadPoolExecutor(3) as ex: list(ex.map(get24,T))
print('n24', sum(os.path.exists(f'{O}/n24/{k}.jpg') for k,_,_ in T), 'of', len(T), flush=True)
c=Client.open("https://planetarycomputer.microsoft.com/api/stac/v1",modifier=pc.sign_inplace)
tf=Transformer.from_crs(32617,4326,always_xy=True)
def cog(year,state,yr,H,rs):
    its=list(c.search(collections=["naip"],bbox=[-81.995,37.195,-81.30,37.552],query={"naip:year":{"eq":year},"naip:state":{"eq":state}}).items())
    geoms=[shape(i.geometry) for i in its]; jobs={}
    for k,x,y in T:
        if os.path.exists(f'{O}/{yr}/{k}.jpg'): continue
        lon,lat=tf.transform(x,y); p=Point(lon,lat).buffer(0.0008 if H>30 else 0.0004)
        for i,g in enumerate(geoms):
            if g.contains(p): jobs.setdefault(i,[]).append((k,x,y)); break
    def run(i):
        n=0
        with rasterio.Env(GDAL_HTTP_MULTIRANGE='YES',GDAL_DISABLE_READDIR_ON_OPEN='EMPTY_DIR'):
            with rasterio.open(its[i].assets['image'].href) as s:
                t2=Transformer.from_crs(32617,s.crs,always_xy=True)
                for k,x,y in jobs[i]:
                    cx,cy=t2.transform(x,y); w=from_bounds(cx-H,cy-H,cx+H,cy+H,s.transform)
                    a=s.read([1,2,3],window=w,out_shape=(3,160,160),resampling=rs,boundless=True)
                    if a.max()==0: continue
                    Image.fromarray(np.moveaxis(a,0,-1)).save(f'{O}/{yr}/{k}.jpg',quality=82); n+=1
        return n
    with ThreadPoolExecutor(4) as ex: print(yr,'new chips',sum(ex.map(run,list(jobs))),'of',sum(len(v) for v in jobs.values()),flush=True)
cog("2025","va",'n25',25,Resampling.bilinear)
cog("2018","wv",'n18',60,Resampling.average)
