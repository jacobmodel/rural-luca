import numpy as np, rasterio
from rasterio.transform import from_origin
from pyproj import Transformer
CRS="EPSG:32617"
BBOX=(-81.995,37.195,-81.300,37.552)
def grid(res):
    t=Transformer.from_crs(4326,CRS,always_xy=True)
    xs,ys=t.transform([BBOX[0],BBOX[2],BBOX[0],BBOX[2]],[BBOX[1],BBOX[1],BBOX[3],BBOX[3]])
    x0=np.floor(min(xs)/res)*res; y1=np.ceil(max(ys)/res)*res
    w=int(np.ceil((max(xs)-x0)/res)); h=int(np.ceil((y1-min(ys))/res))
    return from_origin(x0,y1,res,res), w, h
def save(path, arr, transform, nodata=np.nan, dtype='float32'):
    a=np.atleast_3d(arr)
    if arr.ndim==2: a=arr[None]
    with rasterio.open(path,'w',driver='GTiff',height=a.shape[1],width=a.shape[2],count=a.shape[0],
        dtype=dtype,crs=CRS,transform=transform,nodata=nodata,compress='deflate') as d: d.write(a.astype(dtype))
