import sys, os, json, numpy as np, rasterio, urllib.request, tempfile, time
from rasterio.vrt import WarpedVRT
from rasterio.enums import Resampling
from datetime import datetime, timezone
sys.path.insert(0, sys.argv[1]); from common import grid, CRS, save
out=sys.argv[2]; T,W,H=grid(70)
ents=json.load(open(f'{out}/cmr.json'))['feed']['entry']
def sun_el(dt, lat=37.38, lon=-81.65):
    n=dt.timetuple().tm_yday; h=dt.hour+dt.minute/60
    g=2*np.pi/365*(n-1+(h-12)/24)
    dec=0.006918-0.399912*np.cos(g)+0.070257*np.sin(g)-0.006758*np.cos(2*g)+0.000907*np.sin(2*g)
    eq=229.18*(0.000075+0.001868*np.cos(g)-0.032077*np.sin(g)-0.014615*np.cos(2*g)-0.040849*np.sin(2*g))
    tst=h*60+eq+4*lon; ha=np.radians(tst/4-180)
    return np.degrees(np.arcsin(np.sin(np.radians(lat))*np.sin(dec)+np.cos(np.radians(lat))*np.cos(dec)*np.cos(ha)))
meta=[]
for e in sorted(ents,key=lambda e:e['time_start']):
    gid=e['title']; dt=datetime.fromisoformat(e['time_start'].replace('Z','+00:00'))
    f=f'{out}/{gid}.tif'
    links={l['href'].rsplit('_',1)[-1]:l['href'] for l in e['links'] if l['href'].startswith('https://data.lpdaac') and '/lp-prod-protected/' in l['href'] and l['href'].endswith('.tif')}
    links={k:v for k,v in [(h.split(gid+'_')[-1][:-4],h) for h in links.values()]}
    arr=[]
    try:
        for k,rs in [('LST',Resampling.nearest),('cloud',Resampling.nearest),('QC',Resampling.nearest),('view_zenith',Resampling.nearest)]:
            tmp=tempfile.NamedTemporaryFile(suffix='.tif',delete=False).name
            for a in range(4):
                try: urllib.request.urlretrieve(links[k],tmp); break
                except Exception as ex: time.sleep(3*(a+1)); err=ex
            else: raise err
            with rasterio.open(tmp) as s, WarpedVRT(s,crs=CRS,transform=T,width=W,height=H,resampling=rs) as v:
                arr.append(v.read(1).astype('float32'))
            os.remove(tmp)
    except Exception as ex:
        print(gid,'FAILED',ex,flush=True); continue
    lst,cl,qc,vz=arr
    qcb=qc.astype('uint16') if np.isfinite(qc).all() else np.nan_to_num(qc).astype('uint16')
    good=np.isfinite(lst)&(lst>200)&(cl==0)&((qcb&3)<=1)   # QC bits 0-1: 0 best, 1 nominal
    frac=good.mean(); el=float(sun_el(dt))
    print(gid, dt.strftime('%Y-%m-%d %H:%MZ'), 'sun %.0f'%el, 'good %.2f'%frac, flush=True)
    if frac<0.3: continue
    save(f, np.stack([np.where(good,lst-273.15,np.nan), vz]), T)
    meta.append(dict(id=gid, utc=dt.isoformat(), sun_el=round(el,1), night=bool(el<-6), good=round(float(frac),3)))
    json.dump(meta,open(f'{out}/scenes.json','w'),indent=1)
print(len(meta),'kept')
