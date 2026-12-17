import sys, numpy as np, rasterio
from rasterio.warp import reproject, Resampling, transform_bounds
from rasterio.transform import from_origin
from PIL import Image
D,S=sys.argv[1],sys.argv[2]
B=(-81.995,37.195,-81.300,37.552)
l,b,r,t=transform_bounds('EPSG:4326','EPSG:3857',*B); res=35
w=int(round((r-l)/res)); h=int(round((t-b)/res)); T=from_origin(l,t,(r-l)/w,(t-b)/h)
with rasterio.open(f'{D}/thermal/eco_composite.tif') as s: c=s.read(); Ts=s.transform
def ramp(z,lim=2.0):
    tt=np.clip(np.nan_to_num(z)/lim,-1,1)[...,None]
    lo=np.array([33,102,172]); mid=np.array([247,247,247]); hi=np.array([202,0,32])
    rgb=np.where(tt<0, mid+(lo-mid)*(-tt), mid+(hi-mid)*tt)
    a=np.where(np.isfinite(z), np.clip(np.abs(tt[...,0])*255*1.2+40,0,235),0)
    return np.dstack([rgb,a]).astype('uint8')
for i,n in [(0,'eco_night'),(2,'eco_day')]:
    o=np.full((h,w),np.nan,'float32')
    reproject(c[i],o,src_transform=Ts,src_crs='EPSG:32617',dst_transform=T,dst_crs='EPSG:3857',resampling=Resampling.bilinear,src_nodata=np.nan,dst_nodata=np.nan)
    Image.fromarray(ramp(o),'RGBA').save(f'{S}/img/{n}.webp',quality=80,method=6); print(n,(w,h))
