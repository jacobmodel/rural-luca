"""Merge the lidar roofs; score roofs, addresses and footprints against each other; flag roofs on roads; queue l.
 - a roof is lidar-only (lonly) unless a footprint is within 3 m
 - queue l: lidar-only roofs 40 m2+ with no address point within 30 m
 - on_road: roof touches a 4 m buffer around a road centreline (mostly bridges). Flagged, not removed.
out: D/lidar_roofs.gpkg, W/lidar_scored.gpkg, W/addr_scored2.gpkg, W/bldg_scored2.gpkg, W/cand_l.csv
"""
import glob, json

from ..geo import gdf_wkb, nearest
from ..rules import R, lidar_only, queue_l

ROAD_CLASSES = ['motorway', 'trunk', 'primary', 'secondary', 'tertiary', 'residential', 'unclassified', 'service',
                'living_street', 'track', 'unknown']


def worker_files(C):
    """The lidar worker files in a fixed order: lidar.file_order if set (files not listed follow), else the main
    run's files then the fill run's, by worker number. The order sets the roof row numbers, so the l keys."""
    import os, re
    n = lambda f: (os.path.basename(f)[6] != 'w', int(re.search(r'(\d+)\.jsonl$', f).group(1)))
    found = sorted(glob.glob(C.d('lidar_w*.jsonl')) + glob.glob(C.d('lidar_f*.jsonl')), key=n)
    first = [C.d(f) for f in C.lidar.get('file_order') or [] if os.path.exists(C.d(f))]
    return first + [f for f in found if f not in first]


def roofs(C):
    """Every roof from the lidar worker files, as a GeoDataFrame in proj_crs (area m2, h m)."""
    import geopandas as gpd
    from shapely.geometry import shape
    R_ = [(shape(b['g']), b['a'], b['h']) for f in worker_files(C) for l in open(f) for b in json.loads(l)['b']]
    return gpd.GeoDataFrame(dict(area=[r[1] for r in R_], h=[r[2] for r in R_]), geometry=[r[0] for r in R_], crs=C.proj_crs)


def run(C):
    import geopandas as gpd, pandas as pd
    M, P = C.metric_crs, C.proj_crs
    LI = roofs(C); LI.to_file(C.d('lidar_roofs.gpkg')); LI = LI.to_crs(M)
    KB = gdf_wkb(pd.read_parquet(C.d('buildings.parquet'), columns=['geometry'])).to_crs(M)
    FE = gpd.read_parquet(C.d('fema.parquet')).to_crs(M)
    AD = gpd.read_file(C.d('addr_scored.gpkg')).to_crs(M)
    LI['d_fp'] = nearest(LI, KB, 50); LI['d_ad'] = nearest(LI, AD, 200); LI['d_fe'] = nearest(LI, FE, 200)
    LI['lonly'] = lidar_only(LI.d_fp)
    S = gdf_wkb(pd.read_parquet(C.d('segments.parquet'))).to_crs(M)
    road = S[S['class'].isin(ROAD_CLASSES)] if 'class' in S else S
    LI['on_road'] = LI.intersects(road.buffer(4).union_all())
    LI.to_file(C.w('lidar_scored.gpkg'))
    lo = LI[LI.lonly]
    AD['d_li'] = nearest(AD, lo, 200); AD['d_lia'] = nearest(AD, LI, 200)
    AD.to_file(C.w('addr_scored2.gpkg'))
    B = gpd.read_file(C.d('bldg40_scored.gpkg')).to_crs(M)
    B['d_li'] = nearest(B, LI, 200); B['d_fe'] = nearest(B, FE, 200)
    B.to_file(C.w('bldg_scored2.gpkg'))
    print('lidar roofs', len(LI), 'matched to footprint', int((~LI.lonly).sum()), 'lidar-only', len(lo), 'on road', int(LI.on_road.sum()))
    na = AD[AD.d_fp > R]; print('addr no fp', len(na), 'fema<=30', int((na.d_fe <= R).sum()), 'lidar-only<=30', int((na.d_li <= R).sum()))
    print('bldg no addr', int((B.d_addr > R).sum()), 'with lidar roof<=5', int(((B.d_addr > R) & (B.d_li <= 5)).sum()))
    c = LI[queue_l(LI.d_fp, LI.d_ad, LI.area)].copy(); c['geometry'] = c.representative_point(); c = c.to_crs(P)
    pd.DataFrame(dict(key=['l' + str(i) for i in c.index], x=c.geometry.x, y=c.geometry.y)).to_csv(C.w('cand_l.csv'), index=False)
