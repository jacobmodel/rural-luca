"""Image reads around a spot, shared by the chips, the model and the contact sheets.

Every read is a window of a cloud-optimised file (/vsicurl/ COGs and frames), never a whole download:
- NAIP from the Planetary Computer STAC (signed hrefs);
- the KyFromAbove 3-inch ortho, by tile index (Kentucky);
- KyFromAbove oblique frames through the camera model in obl.py (Kentucky).
`Views` cuts the six 60 m views per spot with a ground-to-pixel affine for each, so overlays can be drawn later.
"""
import json, os, warnings

import numpy as np

from . import obl

VIEWS = ['naip', 'ortho', 'Fwd', 'Bwd', 'Left', 'Right']
CAMS = VIEWS[2:]


def naip_items(C, bbox=None):
    """NAIP items for the config's state and year (signed hrefs)."""
    import planetary_computer as pc
    from pystac_client import Client
    N = C.naip
    c = Client.open(N.stac_api, modifier=pc.sign_inplace)
    return list(c.search(collections=[N.collection], bbox=bbox or N.search_bbox,
                         query={'naip:year': {'eq': str(N.year)}, 'naip:state': {'eq': N.state}}).items())


def ortho_index(C, crs):
    """The county's ortho tile index (step indexes) in `crs`, or None if there is none."""
    import geopandas as gpd
    f = C.d('meta', 'ortho_index.gpkg')
    if not os.path.exists(f): return None
    return gpd.read_file(f).set_crs(C.ortho.index_crs_override, allow_override=True).to_crs(crs)


def eo_frames(C):
    """Oblique exterior orientation (step indexes) with a camera column (Fwd, Bwd, Left, Right, Color)."""
    import pandas as pd
    E = pd.read_parquet(C.d('eo.parquet')); E['cam'] = E.ID.str.split('/').str[1].str.split('_').str[0]
    return E


def mosaic(urls, bounds, px, resampling):
    """Read a px x px window covering `bounds` from each COG in turn; each later tile fills only the pixels still
    empty. Windows outside a tile are zero-filled (boundless)."""
    import rasterio
    from rasterio.windows import from_bounds
    img = np.zeros((3, px, px), np.uint8)
    for u in urls:
        with rasterio.open(u) as s:
            a = s.read([1, 2, 3], window=from_bounds(*bounds, s.transform), out_shape=(3, px, px), boundless=True,
                       fill_value=0, resampling=resampling)
        fill = (img.sum(0) == 0) & (a.sum(0) > 0); img[:, fill] = a[:, fill]
    return img


class Views:
    """Cuts the six 60 m views of a spot. out: pixels per side. hires: area-average resampling (the 768-px views
    of the possible adds); otherwise the pilot's nearest-pixel reads, so the 256-px chips rebuild byte for byte."""

    def __init__(self, C, out=256, hires=False):
        from pyproj import Transformer
        from shapely.geometry import shape
        from rasterio.enums import Resampling
        warnings.filterwarnings('ignore')
        self.C, self.P, self.OB, self.out = C, C.proj_crs, C.obliques, out
        self.HW = 30 * C.FT                                   # half of 60 m, in proj units
        self.rs = Resampling.average if hires else None
        self.rsk = {'resampling': self.rs} if hires else {}
        self.EO = eo_frames(C) if self.OB.enabled else None
        self.OR = ortho_index(C, self.P)
        self.NA = naip_items(C); self.NG = [shape(i.geometry) for i in self.NA]
        self.to_ll = Transformer.from_crs(self.P, 4326, always_xy=True)
        self.nadir_aff = [out / (2 * self.HW), 0, out / 2, 0, -out / (2 * self.HW), out / 2]
        self.n_views = 1 + (self.OR is not None) + (4 if self.OB.enabled else 0)

    def ortho(self, x, y):
        """The ortho tile holding the spot (one tile: a spot near a tile edge gets a cropped, stretched view)."""
        import rasterio
        from rasterio.windows import from_bounds
        from shapely.geometry import Point
        if self.OR is None: return None
        t = self.OR[self.OR.contains(Point(x, y))]
        if not len(t): return None
        HW = self.HW
        with rasterio.open('/vsicurl/' + t.iloc[0].aws_url) as s:
            return s.read([1, 2, 3], window=from_bounds(x - HW, y - HW, x + HW, y + HW, s.transform),
                          out_shape=(3, self.out, self.out), boundless=False, **self.rsk)

    def naip(self, x, y):
        import rasterio
        from pyproj import Transformer
        from rasterio.windows import from_bounds
        from shapely.geometry import Point
        lon, lat = self.to_ll.transform(x, y); p = Point(lon, lat).buffer(0.0006)
        for it, g in zip(self.NA, self.NG):
            if g.contains(p):
                with rasterio.open(it.assets['image'].href) as s:
                    tr = Transformer.from_crs(self.P, s.crs, always_xy=True); cx, cy = tr.transform(x, y); h = 30
                    return s.read([1, 2, 3], window=from_bounds(cx - h, cy - h, cx + h, cy + h, s.transform),
                                  out_shape=(3, self.out, self.out), **self.rsk)
        return None

    def best_frame(self, x, y, cam):
        """The frame of camera `cam` where the spot falls nearest the centre (at the guessed ground height)."""
        R = self.OB.frame_search; E = self.EO
        E = E[(E.cam == cam) & (np.abs(E.X - x) < R) & (np.abs(E.Y - y) < R)]
        best = None
        for e in E.itertuples():
            col, row, _ = obl.sensor(e, x, y, self.OB.z_guess)
            if not (0 < col < e.CamWidthPx and 0 < row < e.CamHeighPx): continue
            dd = np.hypot(col / e.CamWidthPx - .5, row / e.CamHeighPx - .5)
            if best is None or dd < best[0]: best = (dd, e)
        return None if best is None else best[1]

    def oblique(self, x, y, cam):
        """(image, affine, info) for one oblique view, or (None, None, None). The affine maps ground offsets from
        the spot (proj units) to pixels, fitted on a 5x5 grid of projected points (max error in info['err'])."""
        import rasterio
        e = self.best_frame(x, y, cam)
        if e is None: return None, None, None
        OB, HW, OUT = self.OB, self.HW, self.out
        z = obl.ground_z(OB.base_url, e.ID, x, y, OB.dem_sidecar_flipped)
        with rasterio.open('/vsicurl/' + OB.base_url + e.ID + '.tif') as s:
            col, row, _ = obl.sensor(e, x, y, z); cd, rd = obl.deliver(e, col, row, s.width, s.height, 0)
            c2, r2, _ = obl.sensor(e, x + HW, y, z); c3, r3, _ = obl.sensor(e, x, y + HW, z)
            h = int(max(np.hypot(c2 - col, r2 - row), np.hypot(c3 - col, r3 - row)) * s.width / e.CamWidthPx)
            a = obl.read_win(s, cd, rd, h, OUT, self.rs); sc = s.width / e.CamWidthPx
        if a is None: return None, None, None
        g = np.linspace(-1.5 * HW, 1.5 * HW, 5); Pp = []; Q = []
        for dx in g:
            for dy in g:
                cc, rr, _ = obl.sensor(e, x + dx, y + dy, z)
                Pp.append([dx, dy, 1]); Q.append([(cc * sc - cd + h) * OUT / (2 * h), (rr * sc - rd + h) * OUT / (2 * h)])
        A, *_ = np.linalg.lstsq(np.array(Pp), np.array(Q), rcond=None)
        err = float(np.abs(np.array(Pp) @ A - np.array(Q)).max())
        aff = [A[0, 0], A[1, 0], A[2, 0], A[0, 1], A[1, 1], A[2, 1]]
        return a, [round(float(v), 5) for v in aff], {'frame': e.ID, 'z': round(float(z), 1), 'err': round(err, 2)}

    def chip(self, key, x, y, outdir, quality):
        """Write <key>_<view>.webp for every view found and <key>.json ({key, v: {view: {aff, ...}}}).
        Skips a spot whose json exists, so a stopped run resumes."""
        from PIL import Image
        f = os.path.join(outdir, f'{key}.json')
        if os.path.exists(f): return
        meta = {'key': key, 'v': {}}
        for nm, fn in [('naip', self.naip), ('ortho', self.ortho)]:
            try: a = fn(x, y)
            except Exception: a = None
            if a is not None and a.max() > 0:
                Image.fromarray(np.moveaxis(a, 0, -1)).save(os.path.join(outdir, f'{key}_{nm}.webp'), quality=quality)
                meta['v'][nm] = {'aff': self.nadir_aff}
        if self.OB.enabled:
            for cam in CAMS:
                try: a, aff, info = self.oblique(x, y, cam)
                except Exception as ex: a = None; print('err', key, cam, ex, flush=True)
                if a is not None:
                    Image.fromarray(np.moveaxis(a, 0, -1)).save(os.path.join(outdir, f'{key}_{cam}.webp'), quality=quality)
                    meta['v'][cam] = dict(aff=aff, **info)
        json.dump(meta, open(f, 'w'))


def ortho_mosaic(OR, bounds, px, resampling=None):
    """RGB image (PIL) of the ortho over `bounds` (proj units) from the tile index OR, area-averaged by default."""
    from PIL import Image
    from rasterio.enums import Resampling
    from shapely.geometry import box
    urls = ['/vsicurl/' + u for u in OR.aws_url.values[np.sort(OR.sindex.query(box(*bounds), predicate='intersects'))]]
    return Image.fromarray(mosaic(urls, bounds, px, resampling or Resampling.average).transpose(1, 2, 0))
