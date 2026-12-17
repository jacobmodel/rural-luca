import json, os, io, time, sys, requests, numpy as np
from PIL import Image
from concurrent.futures import ThreadPoolExecutor
SID=open('work/va25/sid').read().strip()
S=requests.Session(); S.verify=os.environ.get('CURL_CA_BUNDLE', True)  # session-specific CA path removed for publication
S.mount('https://',requests.adapters.HTTPAdapter(pool_maxsize=32))
plan=json.load(open('work/va25/plan25.json'))
U="https://planetarycomputer.microsoft.com/api/data/v1/mosaic/{}/tiles/WebMercatorQuad/{}/{}/{}@1x.png?collection=naip&assets=image&asset_bidx=image%7C1%2C2%2C3"
T=[(int(z),x,y) for z,ts in plan.items() for x,y in ts]
def fetch(t):
    z,x,y=t; f=f'work/naip25t/{z}_{x}_{y}.png'
    if os.path.exists(f) or os.path.exists(f+'.none'): return
    for a in range(6):
        try:
            r=S.get(U.format(SID,z,x,y),timeout=120)
            if r.status_code==404: open(f+'.none','w'); return
            r.raise_for_status(); open(f,'wb').write(r.content); return
        except Exception: time.sleep(4*(a+1))
    print('FAIL',t,flush=True)
with ThreadPoolExecutor(int(sys.argv[1])) as ex:
    for i,_ in enumerate(ex.map(fetch,T)):
        if i%250==0: print(i,len(T),flush=True)
sheets={}
for z,x,y in T: sheets.setdefault((z,x>>3,y>>3),[]).append((x,y))
idx={}
for (z,X,Y),ts in sheets.items():
    a=np.zeros((2048,2048,4),'uint8'); have=[]
    for x,y in ts:
        f=f'work/naip25t/{z}_{x}_{y}.png'
        if not os.path.exists(f): continue
        t=np.array(Image.open(f).convert('RGBA'))
        if t[...,3].max()==0: continue
        a[(y&7)*256:(y&7)*256+256,(x&7)*256:(x&7)*256+256]=t; have.append((x&7)+8*(y&7))
    if have:
        Image.fromarray(a,'RGBA').save(f'work/naip25/{z}_{X}_{Y}.webp','WEBP',quality=55,method=4); idx[f'{z}_{X}_{Y}']=sorted(have)
json.dump(idx,open('work/naip25_index.json','w'))
print('done',len(idx),'sheets',sum(len(v) for v in idx.values()),'tiles')
