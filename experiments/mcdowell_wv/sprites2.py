# chip sprite sheets limited to the keys the footprint/lidar page uses
import os, json
from PIL import Image
S='site'; src='work/chips'
H=json.load(open(f'{S}/data/homes.json')); LO=json.load(open(f'{S}/data/lidar_only.json'))
keys={'p%d'%r[7] for r in H if r[3]>0} | {f[4] for f in LO}   # missed homes, lidar-only roofs
P=json.load(open('work/points_base.json')); newpids={P['pid'][i] for i,r in enumerate(P['rows']) if r[3]}   # all field-added units
keys|={'p%d'%p for p in newpids}
for f in os.listdir(f'{S}/chips'): os.remove(f'{S}/chips/{f}')
mp={}; T=150; N=10
for yr in ['n24','n18','n25']:
    ks=sorted(k for k in keys if os.path.exists(f'{src}/{yr}/{k}.jpg'))
    for s in range(0,len(ks),N*N):
        sheet=Image.new('RGB',(T*N,T*N),(42,38,35)); name=f'{yr}_{s//(N*N)}'
        for i,k in enumerate(ks[s:s+N*N]):
            im=Image.open(f'{src}/{yr}/{k}.jpg').convert('RGB').resize((T,T),Image.LANCZOS)
            sheet.paste(im,((i%N)*T,(i//N)*T)); mp[f'{k}|{yr}']=[name,i]
        sheet.save(f'{S}/chips/{name}.jpg',quality=72,optimize=True)
json.dump(mp,open(f'{S}/data/chips.json','w'),separators=(',',':'))
print(len(keys),'keys',len(mp),'chips',len(os.listdir(f'{S}/chips')),'sheets')
