import sys, os, json
sys.path.insert(0, os.path.dirname(__file__))
from shapely.geometry import box, mapping
from lidar_bldg import detect
tiles=json.load(open(sys.argv[1])); out=sys.argv[2]; k,N=int(sys.argv[3]),int(sys.argv[4])
done=set()
if os.path.exists(out):
    for l in open(out):
        try: done.add(json.loads(l)['t'])
        except Exception: pass
PAD=30
with open(out,'a') as f:
    for i in range(k,len(tiles),N):
        if i in done: continue
        x0,y0,x1,y1=tiles[i]
        B,info=detect(x0-PAD,y0-PAD,x1+PAD,y1+PAD)
        core=box(x0,y0,x1,y1)
        keep=[dict(g=mapping(b['geom']),a=round(b['area'],1),h=b['height']) for b in B if core.contains(b['geom'].centroid)]
        f.write(json.dumps(dict(t=i,n=(info or {}).get('n',0),b=keep))+'\n'); f.flush()
print('worker',k,'done')
