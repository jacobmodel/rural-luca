import json, math, sys, os, io, time, requests, numpy as np
from PIL import Image
from concurrent.futures import ThreadPoolExecutor
O=math.pi*6378137.0
URL='https://services.wvgis.wvu.edu/arcgis/rest/services/Imagery_BaseMaps_EarthCover/wv_imagery_NAIP_2024_60cm/MapServer/export'
plan={int(z):[tuple(t) for t in v] for z,v in json.load(open('data/tile_plan.json')).items()}
zooms=[int(z) for z in sys.argv[1].split(',')]; Q=int(sys.argv[2]) if len(sys.argv)>2 else 55
S=requests.Session(); S.verify=os.environ.get('CURL_CA_BUNDLE', True)  # session-specific CA path removed for publication
jobs=[]
for z in zooms:
    st={}
    for x,y in plan[z]: st.setdefault((x>>3,y>>3),set()).add((x&7,y&7))
    jobs+= [(z,X,Y,sub) for (X,Y),sub in st.items()]
def run(j):
    z,X,Y,sub=j; out=f'work/naip_tiles/{z}_{X}_{Y}.webp'
    if os.path.exists(out): return out,0
    s=2*O/2**z*8; x0=-O+X*s; y1=O-Y*s
    p=dict(bbox=f'{x0},{y1-s},{x0+s},{y1}',bboxSR=3857,imageSR=3857,size='2048,2048',format='jpg',f='image')
    for a in range(5):
        try:
            r=S.get(URL,params=p,timeout=120); r.raise_for_status()
            im=Image.open(io.BytesIO(r.content)).convert('RGB'); break
        except Exception as e: time.sleep(3*(a+1)); err=e
    else: return out+' FAIL '+str(err),0
    a=np.array(im); m=np.zeros((8,8),bool)
    for sx,sy in sub: m[sy,sx]=True
    big=np.repeat(np.repeat(m,256,0),256,1)
    a[~big]=(40,44,40)
    Image.fromarray(a).save(out,'WEBP',quality=Q,method=4)
    return out,os.path.getsize(out)
with ThreadPoolExecutor(4) as ex:
    tot=0
    for i,(o,sz) in enumerate(ex.map(run,jobs)):
        tot+=sz
        if 'FAIL' in o or i%25==0: print(i,len(jobs),o,round(tot/1e6,1),'MB',flush=True)
idx={f'{z}_{X}_{Y}':sorted([sx+8*sy for sx,sy in sub]) for z,X,Y,sub in jobs}
old=json.load(open('work/naip_index.json')) if os.path.exists('work/naip_index.json') else {}
old.update(idx); json.dump(old,open('work/naip_index.json','w'))
print('done',round(tot/1e6,1),'MB')
