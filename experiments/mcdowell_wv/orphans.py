import sys, numpy as np, pandas as pd, geopandas as gpd, json, rasterio
from sklearn.metrics import roc_auc_score
D=sys.argv[1]
p=gpd.read_file(f'{D}/eval_points.gpkg')
b=gpd.read_file(f'{D}/overture/buildings.gpkg')
tr=gpd.read_file(f'{D}/shape/mcdowell_census_tracts.geojson').to_crs(32617)
abs_=gpd.read_file(f'{D}/shape/database_mcdowell_ABS.geojson').to_crs(32617)
sv=tr[tr.TRACTCE.isin(['953600','953800','953900','954000','954200'])]
b=gpd.sjoin(b, sv[['TRACTCE','geometry']], predicate='intersects').drop(columns='index_right').drop_duplicates('id')
listed=p[(p.status!='background')&(~p.is_new.astype(bool))]   # county R1-R6 list
new=p[p.is_new.astype(bool)]
def dist_to(src, pts):
    j=gpd.sjoin_nearest(src[['id','geometry']], pts[['geometry']], how='left', distance_col='d').drop_duplicates('id').set_index('id')
    return src.id.map(j.d)
b['d_listed']=dist_to(b, listed).values
b['d_abs']=dist_to(b, abs_).values
b['d_new']=dist_to(b, new).values
out={}
for amin in (0,40,60):
    for R in (20,30):
        bb=b[b.area>=amin]
        orph=bb[bb.d_listed>R]
        orph2=orph[orph.d_abs>R]
        hit=orph.d_new<=R; hit2=orph2.d_new<=R
        # recall: new non-vacant units with an orphan footprint within R
        nv=new[new.status!='vacant_unlivable']
        j=gpd.sjoin_nearest(nv[['geometry']], orph[['geometry']], how='left', distance_col='d', max_distance=R)
        rec=j.groupby(level=0).d.min().notna().mean()
        j2=gpd.sjoin_nearest(nv[['geometry']], orph2[['geometry']], how='left', distance_col='d', max_distance=R)
        rec2=j2.groupby(level=0).d.min().notna().mean()
        out[f'area>={amin},R={R}']=dict(footprints=len(bb), orphans=len(orph), orphan_precision=round(hit.mean(),3), recall_new=round(rec,3),
                                       orphans_not_in_ABS=len(orph2), precision_not_in_ABS=round(hit2.mean(),3), recall_not_in_ABS=round(rec2,3))
print(json.dumps(out,indent=1))
print('new non-vacant units:', len(new[new.status!='vacant_unlivable']), ' total new:', len(new))
print('building sources among footprints matched to new units (<=30m):', b[b.d_new<=30].src.value_counts().to_dict())
# do thermal / snow add anything for ranking orphans?
orph=b[(b.d_listed>30)].copy()
xy=[(g.x,g.y) for g in orph.geometry.centroid]
with rasterio.open(f'{D}/thermal/composite.tif') as s: v=np.array(list(s.sample(xy)))
orph['z_all']=v[:,0]; orph['z_cold']=v[:,2]
y=(orph.d_new<=30)
for c in ['z_all','z_cold']:
    m=orph[c].notna(); print('orphan ranking AUC', c, round(roc_auc_score(y[m],orph.loc[m,c]),3), int(y[m].sum()), int(m.sum()))
m=np.isfinite(orph.area); print('orphan ranking AUC area', round(roc_auc_score(y,orph.area),3))
b.to_file(f'{D}/overture/buildings_surveyed.gpkg')
json.dump(out,open(f'{D}/orphan_stats.json','w'))
