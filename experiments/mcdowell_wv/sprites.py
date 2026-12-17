import os, json, sys
from PIL import Image
src,S=sys.argv[1],sys.argv[2]; os.makedirs(f'{S}/chips',exist_ok=True)
mp={}; T=150; N=10
for yr in ['n24','n18','n25']:
    keys=sorted(f[:-4] for f in os.listdir(f'{src}/{yr}'))
    for s in range(0,len(keys),N*N):
        sheet=Image.new('RGB',(T*N,T*N),(42,38,35)); name=f'{yr}_{s//(N*N)}'
        for i,k in enumerate(keys[s:s+N*N]):
            try: im=Image.open(f'{src}/{yr}/{k}.jpg').convert('RGB').resize((T,T),Image.LANCZOS)
            except Exception: continue
            sheet.paste(im,((i%N)*T,(i//N)*T)); mp[f'{k}|{yr}']=[name,i]
        sheet.save(f'{S}/chips/{name}.jpg',quality=72,optimize=True)
json.dump(mp,open(f'{S}/data/chips.json','w'),separators=(',',':'))
print(len(mp), sorted(os.listdir(f'{S}/chips')))
