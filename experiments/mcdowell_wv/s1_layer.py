import numpy as np, rasterio
from rasterio.warp import reproject, Resampling, transform_bounds
from rasterio.transform import from_origin
from scipy.ndimage import uniform_filter
from PIL import Image
B=(-81.995,37.195,-81.300,37.552)
l,b,r,t=transform_bounds('EPSG:4326','EPSG:3857',*B); res=35
w=int(round((r-l)/res)); h=int(round((t-b)/res)); T=from_origin(l,t,(r-l)/w,(t-b)/h)
a={}
for yr in ('2019','2025'):
    with rasterio.open(f'data/s1/s1_{yr}.tif') as s: a[yr]=s.read(1); Ts=s.transform
d=a['2025']-a['2019']; m=np.isfinite(d); d0=np.where(m,d,0)
d=uniform_filter(d0,5)/np.maximum(uniform_filter(m.astype("f4"),5),1e-3); d[~m]=np.nan
o=np.full((h,w),np.nan,'float32')
reproject(d,o,src_transform=Ts,src_crs='EPSG:32617',dst_transform=T,dst_crs='EPSG:3857',resampling=Resampling.bilinear,src_nodata=np.nan,dst_nodata=np.nan)
tt=np.clip(np.nan_to_num(o)/3.0,-1,1)[...,None]
lo=np.array([33,102,172]); mid=np.array([247,247,247]); hi=np.array([202,0,32])
rgb=np.where(tt<0, mid+(lo-mid)*(-tt), mid+(hi-mid)*tt)
al=np.where(np.isfinite(o), np.clip(np.abs(tt[...,0])*255*1.3,0,230),0)
Image.fromarray(np.dstack([rgb,al]).astype('uint8'),'RGBA').save('site/img/s1_change.webp',quality=65,method=6)
print((w,h), np.nanpercentile(d,[5,50,95]))
