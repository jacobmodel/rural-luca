# Step 12. Run the GeoAI building model (torchvision maskrcnn_resnet50_fpn, 2 classes, weights
# building_footprints_usa.pth from opengeos/geoai) on a 512x512 image centred on each point, read from the ortho
# (KENTUCKY-SPECIFIC: KyFromAbove 3-inch ortho, averaged down to RES metres) or from NAIP.
# Keeps detections with score >= 0.3 and mask >= 4 px; later steps apply the 0.5 score and 20 m2 cut.
# usage: s12_detect.py all          (W/det/targets.csv and W/det/fema_noaddr.csv with the config source/res)
#        s12_detect.py points.csv(key,x,y) source(ortho|naip) res_m out.gpkg [threads]
# out:   W/det/targets_<src>_<res>.gpkg, W/det/fema_<src>_<res>.gpkg  (polygons in proj_crs; key, score, area_m2, d m)
import sys, os, numpy as np, pandas as pd, geopandas as gpd, rasterio, torch, warnings
warnings.filterwarnings('ignore')
from rasterio.windows import from_bounds
from rasterio.enums import Resampling
from rasterio.features import shapes
from shapely.geometry import shape, Point, box
from pyproj import Transformer
from concurrent.futures import ThreadPoolExecutor
from torchvision.models.detection import maskrcnn_resnet50_fpn
from rlconfig import load, d, w, naip_items, ROOT
os.environ.setdefault('GDAL_DISABLE_READDIR_ON_OPEN', 'EMPTY_DIR')
C = load(); P = C.proj_crs; MC = C.model
FT = C.FT; N = 512
torch.set_num_threads(int(os.environ.get('TT', MC.torch_threads)))
wp = MC.weights if os.path.isabs(MC.weights) else os.path.join(ROOT, MC.weights)
m = maskrcnn_resnet50_fpn(weights=None, weights_backbone=None, num_classes=2)
m.load_state_dict(torch.load(wp, map_location='cpu', weights_only=True)); m.eval()
_src = {}
def sources(SRC):
    if SRC in _src: return _src[SRC]
    if SRC == 'ortho':
        _src[SRC] = gpd.read_file(d(C, 'meta', 'ortho_index.gpkg')).set_crs(C.ortho.index_crs_override, allow_override=True).to_crs(P)
    else:
        NA = naip_items(C); _src[SRC] = (NA, gpd.GeoDataFrame(geometry=[shape(i.geometry) for i in NA], crs=4326).to_crs(P))
    return _src[SRC]
def read(x, y, SRC, RES):
    HW = N / 2 * RES * FT        # half width in proj units
    b = (x - HW, y - HW, x + HW, y + HW); img = np.zeros((3, N, N), np.uint8)
    if SRC == 'ortho':
        OR = sources(SRC)
        for u in list(OR[OR.intersects(box(*b))].aws_url):
            with rasterio.open('/vsicurl/' + u) as s:
                a = s.read([1, 2, 3], window=from_bounds(*b, s.transform), out_shape=(3, N, N), boundless=True,
                           fill_value=0, resampling=Resampling.average)
            fill = (img.sum(0) == 0) & (a.sum(0) > 0); img[:, fill] = a[:, fill]
    else:
        NA, NG = sources(SRC)
        for i in np.where(NG.intersects(box(*b)))[0]:
            with rasterio.open(NA[i].assets['image'].href) as s:
                tr = Transformer.from_crs(P, s.crs, always_xy=True); cx, cy = tr.transform(x, y); h = N / 2 * RES
                a = s.read([1, 2, 3], window=from_bounds(cx - h, cy - h, cx + h, cy + h, s.transform), out_shape=(3, N, N),
                           boundless=True, fill_value=0, resampling=Resampling.bilinear)
            fill = (img.sum(0) == 0) & (a.sum(0) > 0); img[:, fill] = a[:, fill]
    return img
def detect(pts, SRC, RES, OUT, NT):
    HW = N / 2 * RES * FT
    def run(r):
        try: img = read(r.x, r.y, SRC, RES)
        except Exception as ex: print('readerr', r.key, ex, flush=True); return []
        if (img.sum(0) > 0).mean() < 0.5: return []
        with torch.no_grad():
            o = m([torch.from_numpy(img).float() / 255.0])[0]
        rows = []
        T = rasterio.Affine(2 * HW / N, 0, r.x - HW, 0, -2 * HW / N, r.y + HW)
        for sc, mk in zip(o['scores'].numpy(), o['masks'][:, 0].numpy()):
            if sc < 0.3: continue
            mb = (mk > 0.5).astype(np.uint8)
            if mb.sum() < 4: continue
            polys = [shape(g) for g, v in shapes(mb, mask=mb > 0, transform=T) if v == 1]
            g = max(polys, key=lambda p: p.area)
            rows.append(dict(key=r.key, score=float(sc), area_m2=g.area / FT / FT, d=g.distance(Point(r.x, r.y)) / FT, geometry=g))
        return rows
    allr = []; n = 0
    with ThreadPoolExecutor(NT) as ex:
        for res in ex.map(run, pts.itertuples()):
            allr += res; n += 1
            if n % 25 == 0: print(SRC, RES, n, len(pts), flush=True)
    g = gpd.GeoDataFrame(allr, geometry='geometry', crs=P) if allr else gpd.GeoDataFrame(columns=['key', 'score', 'area_m2', 'd', 'geometry'], geometry='geometry', crs=P)
    g.to_file(OUT); print('DETDONE', SRC, RES, len(pts), len(g), flush=True)
if __name__ == '__main__':
    if sys.argv[1] == 'all':
        S, R = MC.source, float(MC.res_m)
        detect(pd.read_csv(w(C, 'det', 'targets.csv')), S, R, w(C, 'det', f'targets_{S}_{R}.gpkg'), MC.threads)
        detect(pd.read_csv(w(C, 'det', 'fema_noaddr.csv')), S, R, w(C, 'det', f'fema_{S}_{R}.gpkg'), MC.threads)
    else:
        detect(pd.read_csv(sys.argv[1]), sys.argv[2], float(sys.argv[3]), sys.argv[4], int(sys.argv[5]) if len(sys.argv) > 5 else MC.threads)
