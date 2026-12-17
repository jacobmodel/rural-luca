import json, glob, numpy as np, geopandas as gpd, rasterio, sys
from sklearn.metrics import roc_auc_score
D,S=sys.argv[1],sys.argv[2]
p=gpd.read_file(f'{D}/eval_points.gpkg'); s=p.status
occ=s.isin(['occupied','presumed_occupied']); vac=s=='vacant_unlivable'; bg=s=='background'
res=s.isin(['occupied','presumed_occupied','vacant_unlivable','undetermined','unsurveyed_list']); new=p.is_new.astype(bool)&~vac
def auc(a,b,x):
    m=(a|b)&np.isfinite(x)
    if a[m].sum()<20 or b[m].sum()<20: return None
    return round(roc_auc_score(a[m],x[m]),3)
xy=[(g.x,g.y) for g in p.geometry]; scenes=[]
meta={m['date'][:10]:m for m in json.load(open(f'{D}/landsat/scenes.json'))}
for f in sorted(glob.glob(f'{D}/thermal/resid_*.tif')):
    d=f[-14:-4]
    with rasterio.open(f) as r: v=np.array(list(r.sample(xy)))
    scenes.append(dict(date=d, lst=round(float(np.nanmean(v[res.values,0])),1), occ_vac=auc(occ,vac,v[:,2]), res_bg=auc(res,bg,v[:,2]), n_occ=int((occ&np.isfinite(v[:,2])).sum()), snow=round(meta[d]['snow'],2)))
fp={}
for st in ['occupied','presumed_occupied','undetermined','vacant_unlivable','unsurveyed_list']:
    for nw in (False,True):
        m=(s==st)&(p.is_new.astype(bool)==nw)
        if m.sum()<10: continue
        fp[f'{st}|{int(nw)}']=dict(n=int(m.sum()), fp15=round(float((p.d_bldg[m]<=15).mean()),3), fp30=round(float((p.d_bldg[m]<=30).mean()),3))
nw=p.is_new.astype(bool)&(s!='background')
fp['all_new']=dict(n=int(nw.sum()), fp15=round(float((p.d_bldg[nw]<=15).mean()),3), fp30=round(float((p.d_bldg[nw]<=30).mean()),3))
out=dict(thermal_scenes=scenes, thermal_composite=json.load(open(f'{D}/thermal_auc.json')), snow=json.load(open(f'{D}/snow_auc.json')),
         orphans=json.load(open(f'{D}/orphan_stats.json')), footprint_presence=fp,
         counts={k:int(v) for k,v in s.value_counts().items()}, new_by_tract={str(k):int(v) for k,v in p[nw].tract.value_counts().items()})
json.dump(out,open(f'{S}/data/stats.json','w'),indent=1)
print(json.dumps(out['footprint_presence'],indent=0)); print(out['new_by_tract']); print(out['counts'])
