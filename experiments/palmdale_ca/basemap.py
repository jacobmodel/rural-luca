"""One NAIP 2024 overview image of the pilot area in Web Mercator, for a Leaflet imageOverlay.
Writes $R/site_naip.webp and $R/site_naip.json (the page uses the bounds in the json).
usage: R=out/palmdale_ca python basemap.py"""
import json, os, numpy as np, rasterio, geopandas as gpd, planetary_computer as pc
from pystac_client import Client
from rasterio.warp import reproject, Resampling, transform_bounds
from rasterio.transform import from_bounds
from PIL import Image, ImageFilter
R = os.environ.get('R', 'out/palmdale_ca')
a = gpd.read_file(R + '/data/pd_area.geojson'); lo0, la0, lo1, la1 = a.total_bounds
lo0 -= .01; la0 -= .01; lo1 += .01; la1 += .01
x0, y0, x1, y1 = transform_bounds(4326, 3857, lo0, la0, lo1, la1)
RES = 4.0 * 1.21  # ~4 m ground at this latitude
W, H = int((x1 - x0) / RES), int((y1 - y0) / RES); T = from_bounds(x0, y0, x1, y1, W, H)
c = Client.open('https://planetarycomputer.microsoft.com/api/stac/v1', modifier=pc.sign_inplace)
items = list(c.search(collections=['naip'], bbox=[lo0, la0, lo1, la1], query={'naip:year': {'eq': '2024'}, 'naip:state': {'eq': 'ca'}}).items())
print(len(items), W, H, flush=True)
out = np.zeros((3, H, W), np.uint8)
for it in items:
    with rasterio.open(it.assets['image'].href) as s:
        ovr = s.overviews(1); f = next((o for o in ovr if s.res[0] * o <= 4), ovr[-1] if ovr else 1)
        dst = np.zeros((3, H, W), np.uint8)
        with rasterio.open(it.assets['image'].href, overview_level=max(0, ovr.index(f) if f in ovr else 0)) as so:
            for b in range(3):
                reproject(so.read(b + 1), dst[b], src_transform=so.transform, src_crs=so.crs, dst_transform=T, dst_crs=3857, resampling=Resampling.average)
        m = (out.sum(0) == 0) & (dst.sum(0) > 0); out[:, m] = dst[:, m]
    print(it.id, flush=True)
im = Image.fromarray(out.transpose(1, 2, 0)).filter(ImageFilter.UnsharpMask(radius=1.5, percent=60, threshold=2))
im.save(R + '/site_naip.webp', quality=78)
json.dump(dict(bounds=[[la0, lo0], [la1, lo1]], w=W, h=H), open(R + '/site_naip.json', 'w'))
print('done')
