# repack 8x8-tile sheets (2048 px) into 16x16-tile sheets (4096 px) to cut file count
import json, os, sys, numpy as np
from PIL import Image
src,idxf,dst,outidx=sys.argv[1:5]
I=json.load(open(idxf)); os.makedirs(dst,exist_ok=True)
groups={}
for k,subs in I.items():
    z,X,Y=map(int,k.split('_'))
    groups.setdefault((z,X>>1,Y>>1),[]).append((X,Y,subs))
out={}
for (z,X2,Y2),items in groups.items():
    a=np.zeros((4096,4096,4),'uint8'); have=[]
    for X,Y,subs in items:
        im=np.array(Image.open(f'{src}/{z}_{X}_{Y}.webp').convert('RGBA'))
        ox,oy=(X&1)*2048,(Y&1)*2048
        for s in subs:
            sx,sy=s%8,s//8
            a[oy+sy*256:oy+sy*256+256,ox+sx*256:ox+sx*256+256]=im[sy*256:sy*256+256,sx*256:sx*256+256]
            have.append((sx+8*(X&1))+16*(sy+8*(Y&1)))
    f=f'{dst}/{z}_{X2}_{Y2}.webp'
    if a[...,3][a[...,3]>0].min()==255 and len(have)==256: Image.fromarray(a[...,:3]).save(f,'WEBP',quality=55,method=4)
    else: Image.fromarray(a,'RGBA').save(f,'WEBP',quality=55,method=4)
    out[f'{z}_{X2}_{Y2}']=sorted(have)
json.dump(out,open(outidx,'w'),separators=(',',':'))
print(len(out),'sheets', round(sum(os.path.getsize(f'{dst}/'+x) for x in os.listdir(dst))/2**20,1),'MB')
