"""Run the GeoAI building model (torchvision maskrcnn_resnet50_fpn, 2 classes, weights building_footprints_usa.pth from
opengeos/geoai, loaded with weights_only=True) on a 512x512 image centred on each point, read from the ortho (Kentucky:
the KyFromAbove 3-inch ortho, area-averaged to res_m) or from NAIP. Keeps detections with score >= 0.3 and mask >= 4 px;
later steps apply the 0.5 score and 20 m2 cut. Downloads the weights to models/ first if needed.
usage (other point sets): python -m rural_luca.steps.detect points.csv(key,x,y) ortho|naip res_m out.gpkg [threads]
out: W/det/targets_<src>_<res>.gpkg, W/det/fema_<src>_<res>.gpkg  (polygons in proj_crs; key, score, area_m2, d m)
"""
import os, sys

N = 512


def weights(C):
    from ..remote import download
    wp = C.model.weights if os.path.isabs(C.model.weights) else C.repo(C.model.weights)
    return download(C.model.weights_url, wp)


class Model:
    def __init__(self, C):
        import torch
        from torchvision.models.detection import maskrcnn_resnet50_fpn
        torch.set_num_threads(int(os.environ.get('TT', C.model.torch_threads)))
        self.m = maskrcnn_resnet50_fpn(weights=None, weights_backbone=None, num_classes=2)
        self.m.load_state_dict(torch.load(weights(C), map_location='cpu', weights_only=True)); self.m.eval()
        self.C = C; self._src = {}

    def sources(self, src):
        """Ortho tile index or NAIP items (with footprints) in proj_crs, loaded once."""
        import geopandas as gpd
        from shapely.geometry import shape
        from ..imagery import naip_items, ortho_index
        if src not in self._src:
            if src == 'ortho': self._src[src] = ortho_index(self.C, self.C.proj_crs)
            else:
                NA = naip_items(self.C); self._src[src] = (NA, gpd.GeoDataFrame(geometry=[shape(i.geometry) for i in NA], crs=4326).to_crs(self.C.proj_crs))
        return self._src[src]

    def read(self, x, y, src, res):
        import numpy as np, rasterio
        from pyproj import Transformer
        from rasterio.enums import Resampling
        from rasterio.windows import from_bounds
        from shapely.geometry import box
        from ..imagery import mosaic
        HW = N / 2 * res * self.C.FT; b = (x - HW, y - HW, x + HW, y + HW)
        if src == 'ortho':
            OR = self.sources(src)
            return mosaic(['/vsicurl/' + u for u in OR[OR.intersects(box(*b))].aws_url], b, N, Resampling.average)
        NA, NG = self.sources(src); img = np.zeros((3, N, N), np.uint8)
        for i in np.where(NG.intersects(box(*b)))[0]:
            with rasterio.open(NA[i].assets['image'].href) as s:
                tr = Transformer.from_crs(self.C.proj_crs, s.crs, always_xy=True); cx, cy = tr.transform(x, y); h = N / 2 * res
                a = s.read([1, 2, 3], window=from_bounds(cx - h, cy - h, cx + h, cy + h, s.transform), out_shape=(3, N, N),
                           boundless=True, fill_value=0, resampling=Resampling.bilinear)
            fill = (img.sum(0) == 0) & (a.sum(0) > 0); img[:, fill] = a[:, fill]
        return img

    def detect(self, pts, src, res, out, threads):
        """Detections around every point of pts (key, x, y) -> out (GeoPackage in proj_crs)."""
        import geopandas as gpd, numpy as np, rasterio, torch
        from concurrent.futures import ThreadPoolExecutor
        from rasterio.features import shapes
        from shapely.geometry import Point, shape
        FT = self.C.FT; HW = N / 2 * res * FT

        def one(r):
            try: img = self.read(r.x, r.y, src, res)
            except Exception as ex: print('readerr', r.key, ex, flush=True); return []
            if (img.sum(0) > 0).mean() < 0.5: return []
            with torch.no_grad():
                o = self.m([torch.from_numpy(img).float() / 255.0])[0]
            rows = []; T = rasterio.Affine(2 * HW / N, 0, r.x - HW, 0, -2 * HW / N, r.y + HW)
            for sc, mk in zip(o['scores'].numpy(), o['masks'][:, 0].numpy()):
                if sc < 0.3: continue
                mb = (mk > 0.5).astype(np.uint8)
                if mb.sum() < 4: continue
                g = max((shape(g) for g, v in shapes(mb, mask=mb > 0, transform=T) if v == 1), key=lambda p: p.area)
                rows.append(dict(key=r.key, score=float(sc), area_m2=g.area / FT / FT, d=g.distance(Point(r.x, r.y)) / FT, geometry=g))
            return rows
        allr = []; n = 0
        with ThreadPoolExecutor(threads) as ex:
            for res_ in ex.map(one, pts.itertuples()):
                allr += res_; n += 1
                if n % 25 == 0: print(src, res, n, len(pts), flush=True)
        g = gpd.GeoDataFrame(allr, geometry='geometry', crs=self.C.proj_crs) if allr else \
            gpd.GeoDataFrame(columns=['key', 'score', 'area_m2', 'd', 'geometry'], geometry='geometry', crs=self.C.proj_crs)
        g.to_file(out); print('DETDONE', src, res, len(pts), len(g), flush=True)


def outputs(C):
    S, R = C.model.source, float(C.model.res_m)
    return C.w('det', f'targets_{S}_{R}.gpkg'), C.w('det', f'fema_{S}_{R}.gpkg')


def run(C):
    import pandas as pd
    S, R = C.model.source, float(C.model.res_m); M = Model(C)
    for pts, out in zip(('targets.csv', 'fema_noaddr.csv'), outputs(C)):
        if not os.path.exists(out): M.detect(pd.read_csv(C.w('det', pts)), S, R, out, C.model.threads)


if __name__ == '__main__':
    import pandas as pd
    from ..config import load
    C = load(); a = sys.argv[1:]
    Model(C).detect(pd.read_csv(a[0]), a[1], float(a[2]), a[3], int(a[4]) if len(a) > 4 else C.model.threads)
