import glob, numpy as np
from PIL import Image
from scipy.ndimage import binary_opening
n=0
for f in sorted(glob.glob('site/naip/*.webp')):
    a=np.array(Image.open(f).convert('RGB'))
    w=(a.min(2)>=248)
    if w.sum()<5000: continue
    m=binary_opening(w,np.ones((15,15),bool))
    if m.sum()<5000: continue
    al=np.where(m,0,255).astype('uint8')
    Image.fromarray(np.dstack([a,al]),'RGBA').save(f,'WEBP',quality=55,method=4); n+=1; print(f,int(m.sum()))
print('fixed',n)
