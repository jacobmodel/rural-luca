import sys, os, json, time
sys.path.insert(0, os.path.dirname(__file__))
from multiprocessing import Pool
from shapely.geometry import box, mapping
tiles=json.load(open(sys.argv[1])); out=sys.argv[2]; nw=int(sys.argv[3])
done=set()
if os.path.exists(out):
    for l in open(out):
        try: done.add(json.loads(l)['t'])
        except Exception: pass
PAD=30
def work(i):
    from lidar_bldg import detect
    x0,y0,x1,y1=tiles[i]
    for a in range(3):
        try:
            B,info=detect(x0-PAD,y0-PAD,x1+PAD,y1+PAD); break
        except Exception as e:
            time.sleep(5*(a+1)); B,info=None,str(e)
    if B is None: return json.dumps(dict(t=i,err=info))
    core=box(x0,y0,x1,y1)
    keep=[dict(g=mapping(b['geom']),a=round(b['area'],1),h=b['height']) for b in B if core.contains(b['geom'].centroid)]
    return json.dumps(dict(t=i,n=(info or {}).get('n',0),b=keep))
todo=[i for i in range(len(tiles)) if i not in done]
print('todo',len(todo),flush=True)
with Pool(nw) as pool, open(out,'a') as f:
    for k,res in enumerate(pool.imap_unordered(work,todo,chunksize=4)):
        f.write(res+'\n')
        if k%100==0: f.flush(); print(k,time.strftime('%H:%M:%S'),flush=True)
print('finished',flush=True)
