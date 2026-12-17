import json, numpy as np, rasterio, geopandas as gpd
from scipy.ndimage import maximum_filter, median_filter, uniform_filter
from sklearn.metrics import roc_auc_score
g=gpd.read_file('data/eval_points.gpkg')
feat={}
for yr in ('2019','2025'):
    with rasterio.open(f'data/s1/s1_{yr}.tif') as d:
        T=d.transform; vv=d.read(1); vh=d.read(2); n=d.read(3)
    rows,cols=rasterio.transform.rowcol(T,g.geometry.x.values,g.geometry.y.values)
    rows=np.array(rows); cols=np.array(cols)
    for nm,a in (('vv',vv),('vh',vh)):
        a=np.where(np.isfinite(a),a,-30).astype('float32')
        mx=maximum_filter(a,3)           # brightest 10 m cell within ~15 m
        bg=median_filter(a[::1,::1],size=11)  # ~110 m neighbourhood median
        feat[f'{nm}{yr[2:]}']=mx[rows,cols]
        feat[f'{nm}{yr[2:]}_c']=(mx-bg)[rows,cols]
    feat[f'n{yr[2:]}']=n[rows,cols]
for k,v in feat.items(): g[k]=v
g['dvv']=g.vv25-g.vv19; g['dvh']=g.vh25-g.vh19
g['dvv_c']=g.vv25_c-g.vv19_c
def auc(pos,neg,col):
    a=g.loc[pos,col].dropna(); b=g.loc[neg,col].dropna()
    y=np.r_[np.ones(len(a)),np.zeros(len(b))]; s=np.r_[a,b]
    return round(float(roc_auc_score(y,s)),3), int(len(a)), int(len(b))
st=g.status; bgm=st=='background'; home=~bgm
occ=st=='occupied'; vac=st=='vacant_unlivable'; new=g.is_new
listed=home&~new
out={}
for col in ['vv25','vv25_c','vh25','vh25_c','vv19_c']:
    out[f'homes_vs_bg|{col}']=auc(home,bgm,col)
    out[f'new_vs_bg|{col}']=auc(new,bgm,col)
    out[f'occ_vs_vac|{col}']=auc(occ,vac,col)
for col in ['dvv','dvh','dvv_c']:
    out[f'occ_vs_vac|{col}(higher=occ)']=auc(occ,vac,col)
    out[f'new_vs_listed|{col}']=auc(new,listed,col)
    out[f'new_vs_bg|{col}']=auc(new,bgm,col)
for k,v in out.items(): print(f'{k:40s} {v}')
print('median dvv: occ %.2f vac %.2f new %.2f listed %.2f bg %.2f'%tuple(g.loc[m,'dvv'].median() for m in (occ,vac,new,listed,bgm)))
print('counts n19,n25 median', np.nanmedian(g.n19), np.nanmedian(g.n25))
g.drop(columns='geometry').assign(x=g.geometry.x,y=g.geometry.y)[['pid','status','is_new']+list(feat)+['dvv','dvh','dvv_c']].to_csv('data/s1_points.csv',index=False)
json.dump({k:v for k,v in out.items()},open('data/s1_auc.json','w'),indent=1)
