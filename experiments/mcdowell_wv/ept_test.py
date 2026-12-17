import pdal, json, numpy as np, geopandas as gpd, sys, time
p=gpd.read_file('data/eval_points.gpkg')
g=p[p.is_new.astype(bool)].to_crs(3857).geometry.iloc[5]
x,y=g.x,g.y; h=75
pipe={"pipeline":[{"type":"readers.ept","filename":"https://s3-us-west-2.amazonaws.com/usgs-lidar-public/WV_FEMAR3_Southcentral_B4_2018/ept.json",
 "bounds":f"([{x-h},{x+h}],[{y-h},{y+h}])","resolution":0.0}]}
t=time.time(); P=pdal.Pipeline(json.dumps(pipe)); n=P.execute(); a=P.arrays[0]
print('points',n,'in',round(time.time()-t,1),'s; density /m2', round(n/(2*h)**2,1))
c,k=np.unique(a['Classification'],return_counts=True); print('classes',dict(zip(c.tolist(),k.tolist())))
print('gps time range', a['GpsTime'].min(), a['GpsTime'].max())
