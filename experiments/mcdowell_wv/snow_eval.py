import sys, numpy as np, geopandas as gpd, rasterio, json
from scipy import ndimage as ndi
from sklearn.metrics import roc_auc_score
D=sys.argv[1]
p=gpd.read_file(f'{D}/eval_points.gpkg')
b=gpd.read_file(f'{D}/overture/buildings.gpkg')
# roof location: nearest footprint centroid within 30 m, else the point itself
nn=gpd.sjoin_nearest(p[['geometry']].reset_index(), b[['geometry']], how='left', max_distance=30, distance_col='d').drop_duplicates('index').set_index('index')
cent=b.geometry.centroid
roof=[cent.iloc[int(j)] if np.isfinite(j) else g for j,g in zip(nn.index_right.values, p.geometry.values)]
res={}
for iid in sys.argv[2:]:
    with rasterio.open(f'{D}/s2/{iid}.tif') as s: a=s.read(); T=s.transform
    bl,gr,rd,nir,sw,scl=a
    ndsi=np.where((gr+sw)>0.05,(gr-sw)/(gr+sw),np.nan); vis=(bl+gr+rd)/3
    snow=(scl==11).astype('float32')
    # ring = annulus 30-60 m (3-6 px) mean
    yy,xx=np.mgrid[-6:7,-6:7]; rr=np.hypot(yy,xx); k=((rr>=3)&(rr<=6)).astype('float32')
    def ringmean(x):
        m=np.isfinite(x); num=ndi.convolve(np.where(m,x,0),k,mode='nearest'); den=ndi.convolve(m.astype('float32'),k,mode='nearest')
        return num/np.maximum(den,1e-6)
    rn, rv, rs = ringmean(ndsi), ringmean(vis), ringmean(snow)
    rows,cols=rasterio.transform.rowcol(T,[g.x for g in roof],[g.y for g in roof])
    rows=np.clip(rows,0,ndsi.shape[0]-1); cols=np.clip(cols,0,ndsi.shape[1]-1)
    d=iid.split('_')[2]
    p[f'roof_ndsi_{d}']=ndsi[rows,cols]; p[f'ring_ndsi_{d}']=rn[rows,cols]
    p[f'melt_{d}']=rn[rows,cols]-ndsi[rows,cols]          # + = roof less snowy than surroundings
    p[f'dark_{d}']=rv[rows,cols]-vis[rows,cols]           # + = roof darker than surroundings
    p[f'ring_snow_{d}']=rs[rows,cols]
    ctx=(p[f'ring_snow_{d}']>0.5)                          # snowy surroundings (SCL snow in 30-60 m ring)
    s=p.status; occ=s.isin(['occupied','presumed_occupied']); vac=s=='vacant_unlivable'; bg=s=='background'
    resd=s.isin(['occupied','presumed_occupied','vacant_unlivable','undetermined','unsurveyed_list']); new=p.is_new.astype(bool)&~vac
    def auc(a,bm,col):
        m=(a|bm)&ctx&np.isfinite(p[col])
        return (round(roc_auc_score(a[m],p.loc[m,col]),3), int((a&m).sum()), int((bm&m).sum())) if (a&m).sum()>20 and (bm&m).sum()>20 else None
    res[d]={col:{'occ_vs_vac':auc(occ,vac,col),'confocc_vs_vac':auc(s=='occupied',vac,col),'res_vs_bg':auc(resd,bg,col),'new_vs_bg':auc(new,bg,col)} for col in [f'melt_{d}',f'dark_{d}']}
    print(d,'points in snowy context:',int(ctx.sum()), json.dumps(res[d]))
    print(p[ctx].groupby('status')[[f'melt_{d}',f'dark_{d}']].median().round(3))
p.to_file(f'{D}/eval_points.gpkg'); json.dump(res,open(f'{D}/snow_auc.json','w'))
