import pdal, json, numpy as np, sys, os
from scipy import ndimage as ndi
import rasterio.features
from rasterio.transform import from_origin
from shapely.geometry import shape
EPT="https://s3-us-west-2.amazonaws.com/usgs-lidar-public/WV_FEMAR3_Southcentral_B4_2018/ept.json"
K=np.cos(np.radians(37.38))          # 3857 -> ground scale
CELL=1.25                            # 3857 units (~1.0 m on ground)
def detect(x0,y0,x1,y1, min_area=30, max_area=3000):
    pipe={"pipeline":[{"type":"readers.ept","filename":EPT,"bounds":f"([{x0},{x1}],[{y0},{y1}])","threads":3},
        {"type":"filters.range","limits":"Classification![7:7],Classification![18:18]"}]}
    P=pdal.Pipeline(json.dumps(pipe)); n=P.execute()
    if n==0: return [], None
    a=P.arrays[0]
    W=int(np.ceil((x1-x0)/CELL)); H=int(np.ceil((y1-y0)/CELL))
    c=np.clip(((a['X']-x0)/CELL).astype(int),0,W-1); r=np.clip(((y1-a['Y'])/CELL).astype(int),0,H-1)
    # height above ground from a 1-cell ground-minimum grid, gaps filled from nearest ground cell
    gr=a['Classification']==2
    gz=np.full(W*H,np.inf); np.minimum.at(gz,(r*W+c)[gr],a['Z'][gr]); gz=gz.reshape(H,W)
    miss=~np.isfinite(gz)
    if miss.all(): return [], dict(n=n, roof_cells=0)
    ii=ndi.distance_transform_edt(miss,return_distances=False,return_indices=True)
    gz=gz[ii[0],ii[1]]; gz=ndi.median_filter(gz,3)
    hag=a['Z']-gz[r,c]; ng=(a['Classification']!=2)&(hag>2.0)&(hag<25)
    single=(a['NumberOfReturns']==1)
    idx=r*W+c
    def acc(m,w=None): return np.bincount(idx[m],weights=None if w is None else w[m],minlength=W*H).reshape(H,W)
    n_all=acc(np.ones_like(ng)); n_ng=acc(ng); n_sg=acc(ng&single)
    hmax=np.full(W*H,-1.0); np.maximum.at(hmax,idx[ng],hag[ng]); hmax=hmax.reshape(H,W)
    hmin=np.full(W*H,99.0); np.minimum.at(hmin,idx[ng],hag[ng]); hmin=hmin.reshape(H,W)
    # roof-like cell: most points are elevated single returns with little vertical spread
    roof=(n_ng>=3)&(n_sg>=0.75*n_ng)&(n_ng>=0.6*n_all)&((hmax-hmin)<1.5)&(hmax>=2.5)
    roof=ndi.binary_opening(roof,iterations=1); roof=ndi.binary_closing(roof,iterations=1)
    lab,nl=ndi.label(roof)
    T=from_origin(x0,y1,CELL,CELL); out=[]
    if nl:
        areas=ndi.sum(roof,lab,range(1,nl+1))*(CELL*K)**2
        keep=np.zeros(nl+1,bool); keep[1:]=(areas>=min_area)&(areas<=max_area)
        m=keep[lab]
        for geom,v in rasterio.features.shapes(lab.astype('int32'),mask=m,transform=T):
            g=shape(geom).simplify(CELL*0.7)
            hh=float(np.median(hmax[lab==int(v)]))
            out.append(dict(geom=g, area=float(areas[int(v)-1]), height=round(hh,1)))
    return out, dict(n=n, roof_cells=int(roof.sum()))
if __name__=='__main__':
    # quick test around a few new units
    import geopandas as gpd
    p=gpd.read_file(sys.argv[1]); p=p[p.is_new.astype(bool)].to_crs(3857)
    for i in [0,5,40,80,120]:
        g=p.geometry.iloc[i]; h=100
        b,info=detect(g.x-h,g.y-h,g.x+h,g.y+h)
        d=min([bb['geom'].distance(g)*K for bb in b], default=None)
        print(i, info, 'buildings', len(b), 'nearest to new unit (m)', None if d is None else round(d,1), 'd_fp(MS/OSM)', round(p.d_bldg.iloc[i],1))
