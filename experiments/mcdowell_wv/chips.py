import sys, os, csv, time, urllib.request, concurrent.futures as cf, numpy as np
D,out=sys.argv[1],sys.argv[2]; os.makedirs(f'{out}/n24',exist_ok=True); os.makedirs(f'{out}/n18',exist_ok=True)
rows=list(csv.DictReader(open(f'{D}/chip_targets.csv')))
H=60; S=160
U="https://services.wvgis.wvu.edu/arcgis/rest/services/Imagery_BaseMaps_EarthCover/wv_imagery_NAIP_2024_60cm/MapServer/export"
def get24(r):
    f=f"{out}/n24/{r['key']}.jpg"
    if os.path.exists(f): return
    x,y=float(r['x']),float(r['y'])
    url=f"{U}?bbox={x-H},{y-H},{x+H},{y+H}&bboxSR=32617&imageSR=32617&size={S},{S}&format=jpg&f=image"
    for k in range(4):
        try:
            d=urllib.request.urlopen(url,timeout=60).read()
            if d[:2]==b'\xff\xd8': open(f,'wb').write(d); return
        except Exception as e: pass
        time.sleep(2*(k+1))
with cf.ThreadPoolExecutor(3) as ex: list(ex.map(get24,rows))
print('n24 done', len(os.listdir(f'{out}/n24')), flush=True)
# NAIP Dec 2018 (leaf-off) from Planetary Computer, new units only
import rasterio
from rasterio.windows import from_bounds
from rasterio.enums import Resampling
from PIL import Image
from pystac_client import Client
import planetary_computer as pc
from shapely.geometry import box
from pyproj import Transformer
c=Client.open("https://planetarycomputer.microsoft.com/api/stac/v1", modifier=pc.sign_inplace)
items=[i for i in c.search(collections=["naip"], bbox=[-81.995,37.195,-81.30,37.552], query={"naip:year":{"eq":"2018"}}).items()]
print('2018 items', len(items), flush=True)
tf=Transformer.from_crs(32617,4326,always_xy=True)
for r in rows:
    if r['kind']!='new_unit': continue
    f=f"{out}/n18/{r['key']}.jpg"
    if os.path.exists(f): continue
    x,y=float(r['x']),float(r['y']); lon,lat=tf.transform(x,y)
    it=next((i for i in items if box(*i.bbox).contains(box(lon-0.0008,lat-0.0008,lon+0.0008,lat+0.0008))),None)
    if it is None: continue
    with rasterio.open(it.assets['image'].href) as s:
        t2=Transformer.from_crs(32617,s.crs,always_xy=True); cx,cy=t2.transform(x,y)
        w=from_bounds(cx-H,cy-H,cx+H,cy+H,s.transform)
        a=s.read([1,2,3],window=w,out_shape=(3,S,S),resampling=Resampling.average,boundless=True)
    Image.fromarray(np.moveaxis(a,0,-1)).save(f,quality=80)
print('n18 done', len(os.listdir(f'{out}/n18')))
