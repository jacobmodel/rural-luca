import sys, json, numpy as np, rasterio, time
from rasterio.vrt import WarpedVRT
from rasterio.enums import Resampling
from pystac_client import Client
import planetary_computer as pc
sys.path.insert(0, sys.argv[1]); from common import grid, CRS, save, BBOX
out=sys.argv[2]; T,W,H=grid(10)
c=Client.open("https://planetarycomputer.microsoft.com/api/stac/v1", modifier=pc.sign_inplace)
periods={'2019':['2019-03-01/2019-10-31'], '2025':['2025-03-01/2025-10-31','2026-03-01/2026-08-31']}
meta={}
for name,ranges in periods.items():
    items=[i for r in ranges for i in c.search(collections=['sentinel-1-rtc'], bbox=list(BBOX), datetime=r).items()]
    items=[i for i in items if i.properties.get('sat:relative_orbit')==150]
    acc={b:np.zeros((H,W),'float64') for b in ['vv','vh']}; cnt={b:np.zeros((H,W),'uint16') for b in ['vv','vh']}
    used=[]
    for it in sorted(items,key=lambda i:i.datetime):
        it=pc.sign(it)
        try:
            for b in ['vv','vh']:
                with rasterio.open(it.assets[b].href) as s, WarpedVRT(s,crs=CRS,transform=T,width=W,height=H,resampling=Resampling.bilinear,src_nodata=s.nodata) as v:
                    x=v.read(1,masked=True).filled(np.nan).astype('float32')
                ok=np.isfinite(x)&(x>0)
                acc[b][ok]+=x[ok]; cnt[b][ok]+=1
            used.append(it.properties['datetime'][:10]); print(name, it.id, flush=True)
        except Exception as e: print('skip',it.id,e,flush=True)
    vv=10*np.log10(acc['vv']/np.maximum(cnt['vv'],1)); vh=10*np.log10(acc['vh']/np.maximum(cnt['vh'],1))
    vv[cnt['vv']==0]=np.nan; vh[cnt['vh']==0]=np.nan
    save(f'{out}/s1_{name}.tif', np.stack([vv,vh,cnt['vv'].astype('float32')]), T)
    meta[name]=used
json.dump(meta,open(f'{out}/s1_dates.json','w'),indent=1); print('done')
