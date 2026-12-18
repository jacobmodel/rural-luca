"""Camera model for KyFromAbove Phase 3 oblique frames (Kentucky only).

Each frame has an exterior orientation (X, Y, Z, Omega, Phi, Kappa in EPSG:3089 ft and degrees) and camera
constants in the EO GeoPackage, and a small DEM sidecar (<frame>.json) used for the ground height.
sensor() projects a ground point into the frame's sensor pixels; deliver() maps sensor pixels to the delivered
TIFF, which may be rotated 90 degrees relative to the sensor.
"""
from functools import lru_cache

import numpy as np


def rotation(o, p, k):
    """Omega-phi-kappa rotation matrix (degrees)."""
    o, p, k = np.radians([o, p, k])
    Ro = np.array([[1, 0, 0], [0, np.cos(o), np.sin(o)], [0, -np.sin(o), np.cos(o)]])
    Rp = np.array([[np.cos(p), 0, -np.sin(p)], [0, 1, 0], [np.sin(p), 0, np.cos(p)]])
    Rk = np.array([[np.cos(k), np.sin(k), 0], [-np.sin(k), np.cos(k), 0], [0, 0, 1]])
    return Rk @ Rp @ Ro


@lru_cache(maxsize=8192)
def _sidecar(url):
    import requests
    s = requests.get(url, timeout=60).json()
    return np.array(s['value'], float), s['cellSize'], s['lowerLeftX'], s['lowerLeftY']


def ground_z(base_url, fid, x, y, flipped=True):
    """Ground height under (x, y) from the frame's DEM sidecar (nearest cell, clamped to the grid).
    flipped: the sidecar's rows run south to north (true for Phase 3, found by trial)."""
    v, c, llx, lly = _sidecar(base_url + fid + '.json'); n = v.shape[0]
    j = (x - llx) / c; i = (y - lly) / c
    if not flipped: i = n - 1 - i      # row 0 = north
    i = int(round(np.clip(i, 0, n - 1))); j = int(round(np.clip(j, 0, v.shape[1] - 1)))
    return v[i, j]


def sensor(e, x, y, z):
    """Ground point -> (col, row, depth) in sensor pixels of frame e."""
    M = rotation(e.Omega, e.Phi, e.Kappa); u, v, w = M @ np.array([x - e.X, y - e.Y, z - e.Z])
    f = e.CamFocalMm; xm = -f * u / w; ym = -f * v / w; px = e.CamCCDResU / 1000
    col = e.CamWidthPx / 2 + (xm - e.CamPpxMm) / px; row = e.CamHeighPx / 2 - (ym + e.CamPpyMm) / px
    return col, row, w


def deliver(e, col, row, Wd, Hd, mode):
    """Sensor pixel -> pixel of the delivered Wd x Hd image (handles a 90-degree rotation)."""
    W, H = e.CamWidthPx, e.CamHeighPx
    if W > H and Wd > Hd or W < H and Wd < Hd:   # no rotation
        s = Wd / W; return [(col * s, row * s), ((W - col) * s, (H - row) * s)][mode % 2]
    s = Hd / W
    return [((H - row) * s, col * s), (row * s, (W - col) * s)][mode % 2]


def read_win(s, cd, rd, h, out=300, resampling=None):
    """Read a (2h x 2h)-pixel window centred on (cd, rd) from an open frame, scaled to out x out, zero-padded at
    the frame's edges. None if less than 50 px of the window is inside the frame."""
    from rasterio.windows import Window
    c0 = int(max(0, cd - h)); r0 = int(max(0, rd - h)); c1 = int(min(s.width, cd + h)); r1 = int(min(s.height, rd + h))
    if c1 - c0 < 50 or r1 - r0 < 50: return None
    a = s.read([1, 2, 3], window=Window(c0, r0, c1 - c0, r1 - r0), out_shape=(3, int(out * (r1 - r0) / (2 * h)), int(out * (c1 - c0) / (2 * h))),
               **({'resampling': resampling} if resampling is not None else {}))
    full = np.zeros((3, out, out), np.uint8); oc = int(out * (c0 - (cd - h)) / (2 * h)); orr = int(out * (r0 - (rd - h)) / (2 * h))
    full[:, orr:orr + a.shape[1], oc:oc + a.shape[2]] = a[:, :out - orr, :out - oc]; return full
