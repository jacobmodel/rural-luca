import json, math, numpy as np, geopandas as gpd
from shapely.geometry import box
from shapely.ops import unary_union
from shapely import STRtree
R=6378137.0; O=math.pi*R
def tb(z,x,y):
    s=2*O/2**z; return box(-O+x*s, O-(y+1)*s, -O+(x+1)*s, O-y*s)
def tiles_for(geom,z):
    s=2*O/2**z; x0,y0,x1,y1=geom.bounds
    xs=range(int((x0+O)//s), int((x1+O)//s)+1); ys=range(int((O-y1)//s), int((O-y0)//s)+1)
    cand=[(x,y) for x in xs for y in ys]
    tr=STRtree([tb(z,x,y) for x,y in cand]); hit=tr.query(geom,predicate='intersects')
    return sorted({cand[i] for i in np.atleast_1d(hit).ravel()})
pts=gpd.read_file('data/eval_points.gpkg').to_crs(3857)
pts=pts[pts.status!='background']
fp=gpd.read_file('data/overture/buildings_surveyed.gpkg').to_crs(3857)
zone=gpd.read_file('data/lidar_zone.gpkg').to_crs(3857).union_all()
tr=gpd.read_file('data/shape/mcdowell_census_tracts.geojson').to_crs(3857).union_all()
K=math.cos(math.radians(37.38))
near=unary_union(list(pts.geometry.buffer(70/K)))
plan={}
plan[12]=tiles_for(tr.buffer(500),12)
plan[14]=tiles_for(tr,14)
plan[15]=tiles_for(zone,15)
plan[16]=tiles_for(zone,16)
plan[17]=tiles_for(near,17)
for z,t in plan.items(): print(z,len(t))
json.dump({str(k):v for k,v in plan.items()},open('data/tile_plan.json','w'))
