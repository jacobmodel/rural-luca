import json, numpy as np, pandas as pd
from sklearn.metrics import roc_auc_score
p=pd.read_csv('data/s1_points.csv'); s=p.status
occ=s.isin(['occupied','presumed_occupied']); vac=s=='vacant_unlivable'; bg=s=='background'; res=~bg
new=p.is_new.astype(bool)&~vac
def auc(a,b,x):
    m=(a|b)&np.isfinite(x); return round(roc_auc_score(a[m],x[m]),3)
o={}
for k,col in [('vv','vv25_c'),('vh','vh25_c'),('dvv','dvv')]:
    o[k]=dict(occ_vac=auc(occ,vac,p[col]),res_bg=auc(res,bg,p[col]),new_bg=auc(new,bg,p[col]))
o['median_dvv']={k:round(float(p.dvv[m].median()),2) for k,m in [('occ',occ),('vac',vac),('new',new),('bg',bg)]}
S=json.load(open('site/data/stats.json')); S.pop('snow',None); S['s1']=o
d=json.load(open('data/s1/s1_dates.json')); S['s1']['n_dates']={k:len(set(v)) for k,v in d.items()}
json.dump(S,open('site/data/stats.json','w'),indent=1); print(json.dumps(o,indent=1), S['s1']['n_dates'])
