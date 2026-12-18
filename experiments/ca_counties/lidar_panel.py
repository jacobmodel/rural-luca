"""Lidar height picture of one square from the county's USGS 3DEP point cloud (EPT), for counties with
CFG['lidar']['kind'] == 'ept'. Same colours as the raster panel in views.py: hillshade of the top surface; grey = ground;
orange to brown = roof cells by the lidar_ept.py roof rule (darker = taller); light to dark green = other things
1 to 3 m, 3 to 10 m and taller above ground (mostly trees).
Run with the PDAL Python (envs/pdal.yml): views.py calls it once per view.
usage: COUNTY=napa python lidar_panel.py x0 y0 x1 y1 px out.png   (UTM 10N box)"""
import os, sys
import numpy as np
from PIL import Image
from scipy import ndimage as ndi
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lidar_ept import read

x0, y0, x1, y1 = map(float, sys.argv[1:5]); px = int(sys.argv[5]); out = sys.argv[6]
a, n = read(x0, y0, x1, y1)
N = 256; cell = (x1 - x0) / N
if a is None:
    Image.new('RGB', (px, px), (60, 60, 60)).save(out); sys.exit()
X, Y, Z = a['X'], a['Y'], a['Z']; gr = a['Classification'] == 2


def grid(cs):
    W = int(np.ceil((x1 - x0) / cs)); H = int(np.ceil((y1 - y0) / cs))
    c = np.clip(((X - x0) / cs).astype(int), 0, W - 1); r = np.clip(((y1 - Y) / cs).astype(int), 0, H - 1)
    return W, H, r, c


def fill(g):
    m = ~np.isfinite(g)
    if m.all(): g[:] = 0
    elif m.any(): ii = ndi.distance_transform_edt(m, return_distances=False, return_indices=True); g[:] = g[ii[0], ii[1]]
    return g


# fine grid: top surface and ground for the hillshade and heights
W, H, r, c = grid(cell); idx = r * W + c
top = np.full(W * H, -np.inf); np.maximum.at(top, idx, Z); top = fill(top.reshape(H, W))
gz = np.full(W * H, np.inf); np.minimum.at(gz, idx[gr], Z[gr]); gz = ndi.median_filter(fill(gz.reshape(H, W)), 5)
h = np.clip(top - gz, 0, 40)
# 1 m grid: the roof rule (flat, single-return, non-ground), then up to the fine grid
W1, H1, r1, c1 = grid(1.0); i1 = r1 * W1 + c1
g1 = np.full(W1 * H1, np.inf); np.minimum.at(g1, i1[gr], Z[gr]); g1 = ndi.median_filter(fill(g1.reshape(H1, W1)), 3)
hag = Z - g1[r1, c1]; ng = (~gr) & (hag > 2.0) & (hag < 25); single = a['NumberOfReturns'] == 1
acc = lambda m: np.bincount(i1[m], minlength=W1 * H1).reshape(H1, W1)
n_all, n_ng, n_sg = acc(np.ones_like(ng)), acc(ng), acc(ng & single)
hmax = np.full(W1 * H1, -1.0); np.maximum.at(hmax, i1[ng], hag[ng]); hmax = hmax.reshape(H1, W1)
hmin = np.full(W1 * H1, 99.0); np.minimum.at(hmin, i1[ng], hag[ng]); hmin = hmin.reshape(H1, W1)
roof = (n_ng >= 3) & (n_sg >= 0.75 * n_ng) & (n_ng >= 0.6 * n_all) & ((hmax - hmin) < 1.5) & (hmax >= 2.5)
roof = ndi.binary_closing(ndi.binary_opening(roof), iterations=1)
lab, nl = ndi.label(roof)
if nl:
    ar = ndi.sum(roof, lab, range(1, nl + 1)); keep = np.zeros(nl + 1, bool); keep[1:] = ar >= 12; roof = keep[lab]
yy, xx = np.mgrid[0:H, 0:W]
bld = roof[np.clip(((yy + 0.5) * cell).astype(int), 0, H1 - 1), np.clip(((xx + 0.5) * cell).astype(int), 0, W1 - 1)] & (h >= 2)

dy, dx = np.gradient(top, cell); sh = np.clip(0.62 + 0.38 * ((-dx - dy) / np.sqrt(1 + dx * dx + dy * dy)), 0.15, 1)[..., None]
rgb = np.empty((H, W, 3)); rgb[:] = [120, 120, 120]
veg = h >= 1
rgb[veg & (h < 3)] = [150, 200, 120]; rgb[veg & (h >= 3) & (h < 10)] = [70, 150, 70]; rgb[veg & (h >= 10)] = [25, 90, 40]
rgb = rgb * sh
t = np.clip((h - 2) / 10, 0, 1)[..., None]
rgb = np.where(bld[..., None], ((1 - t) * np.array([255, 185, 90]) + t * np.array([190, 80, 20])) * (0.8 + 0.2 * sh), rgb)
Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8)).resize((px, px), Image.BICUBIC).save(out)
