"""Height above ground from the USGS 2023 EPT over a UTM 11N box, as a PNG on stdout (grey hillshade + height tint)."""
import json, sys, io
import numpy as np, pdal, rasterio  # rasterio import sets the PROJ data path PDAL needs here

from scipy import ndimage as ndi
from PIL import Image
from pyproj import Transformer
x0, y0, x1, y1, px = *map(float, sys.argv[1:5]), int(sys.argv[5])
TM = Transformer.from_crs(32611, 3857, always_xy=True)
xs, ys = TM.transform([x0, x1, x0, x1], [y0, y0, y1, y1])
P = pdal.Pipeline(json.dumps([{"type": "readers.ept", "filename": "https://s3-us-west-2.amazonaws.com/usgs-lidar-public/CA_LosAngeles_1_B23/ept.json",
      "bounds": f"([{min(xs)},{max(xs)}],[{min(ys)},{max(ys)}])", "threads": 4},
      {"type": "filters.range", "limits": "Classification![7:7],Classification![18:18]"},
      {"type": "filters.reprojection", "in_srs": "EPSG:3857", "out_srs": "EPSG:32611"}]))
P.execute(); a = P.arrays[0]; cell = (x1 - x0) / 256
W = H = 256; c = np.clip(((a['X'] - x0) / cell).astype(int), 0, W - 1); r = np.clip(((y1 - a['Y']) / cell).astype(int), 0, H - 1)
idx = r * W + c; Z = a['Z']; gr = a['Classification'] == 2
top = np.full(W * H, -np.inf); np.maximum.at(top, idx, Z); top = top.reshape(H, W)
gz = np.full(W * H, np.inf); np.minimum.at(gz, idx[gr], Z[gr]); gz = gz.reshape(H, W)
for g in (top, gz):
    m = ~np.isfinite(g)
    if m.all(): g[:] = 0
    elif m.any(): ii = ndi.distance_transform_edt(m, return_distances=False, return_indices=True); g[:] = g[ii[0], ii[1]]
gz = ndi.median_filter(gz, 5); h = np.clip(top - gz, 0, 12)
dy, dx = np.gradient(top, cell); sh = np.clip(0.6 + 0.4 * ((-dx - dy) / np.sqrt(1 + dx * dx + dy * dy)), 0, 1)
t = np.clip(h / 8, 0, 1)
rgb = np.stack([sh * (60 + 195 * t), sh * (60 + 120 * t * (1 - t) * 4 * 0.5 + 40 * (1 - t)), sh * (60 + 140 * (1 - t))], -1)
rgb[h < 1.0] = (sh[h < 1.0, None] * np.array([90, 90, 90]))
im = Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8)).resize((px, px), Image.BICUBIC)
b = io.BytesIO(); im.save(b, 'PNG'); sys.stdout.buffer.write(b.getvalue())
