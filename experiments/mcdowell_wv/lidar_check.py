import sys, numpy as np, geopandas as gpd, matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
sys.path.insert(0,'scripts'); from lidar_bldg import detect, K
p=gpd.read_file('data/eval_points.gpkg').to_crs(3857); b=gpd.read_file('data/overture/buildings.gpkg').to_crs(3857)
new=p[p.is_new.astype(bool)]
fig,axs=plt.subplots(1,3,figsize=(18,6))
for ax,i in zip(axs,[5,40,120]):
    g=new.geometry.iloc[i]; h=120
    L,_=detect(g.x-h,g.y-h,g.x+h,g.y+h)
    lg=gpd.GeoSeries([d['geom'] for d in L],crs=3857)
    fp=b.cx[g.x-h:g.x+h,g.y-h:g.y+h]
    fp.boundary.plot(ax=ax,color='k',lw=1); 
    if len(lg): lg.plot(ax=ax,color='red',alpha=.5)
    pp=p.cx[g.x-h:g.x+h,g.y-h:g.y+h]
    pp[~pp.is_new.astype(bool)].plot(ax=ax,color='blue',markersize=12); pp[pp.is_new.astype(bool)].plot(ax=ax,color='orange',markersize=30)
    hit=fp.intersects(lg.union_all()).mean() if len(lg) else 0
    extra=(~lg.intersects(fp.union_all())).sum() if len(lg) and len(fp) else len(lg)
    ax.set_title(f'MS/OSM fp {len(fp)}, matched by lidar {hit:.0%}; lidar-only {extra}')
    ax.set_xlim(g.x-h,g.x+h); ax.set_ylim(g.y-h,g.y+h)
plt.savefig('work/lidar_check.png',dpi=70,bbox_inches='tight')
