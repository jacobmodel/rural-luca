import geopandas as gpd, pandas as pd, sys
D=sys.argv[1]
p=gpd.read_file(f'{D}/eval_points.gpkg'); b=gpd.read_file(f'{D}/overture/buildings_surveyed.gpkg')
new=p[p.is_new.astype(bool)]
t1=pd.DataFrame({'key':'p'+new.pid.astype(int).astype(str),'x':new.geometry.x,'y':new.geometry.y,'kind':'new_unit'})
o=b[(b.area>=40)&(b.d_listed>30)]
c=o.geometry.centroid
t2=pd.DataFrame({'key':'b'+pd.Series(range(len(o))).astype(str).values,'bid':o.id.values,'x':c.x.values,'y':c.y.values,'kind':'orphan_fp'})
t=pd.concat([t1,t2],ignore_index=True); t.to_csv(f'{D}/chip_targets.csv',index=False); print(t.kind.value_counts())
