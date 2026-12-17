import time, json, pdal, sys
sys.path.insert(0,'scripts'); import lidar_bldg as L
x0,y0,x1,y1=json.load(open('data/lidar_tiles.json'))[2000]
t=time.time(); P=pdal.Pipeline(json.dumps({"pipeline":[{"type":"readers.ept","filename":L.EPT,"bounds":f"([{x0},{x1}],[{y0},{y1}])"}]})); n=P.execute(); t1=time.time()-t
t=time.time(); B,info=L.detect(x0,y0,x1,y1); t2=time.time()-t
print('read only',n,round(t1,1),'s; full detect',round(t2,1),'s')
