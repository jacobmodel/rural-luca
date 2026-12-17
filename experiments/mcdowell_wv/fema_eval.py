# score FEMA USA Structures against the SHAPE field data, inside the processed lidar zone (same rules as footprints)
import json, glob, numpy as np, pandas as pd, geopandas as gpd
from shapely.geometry import box
D='data'; S='site'; R=30
T=json.load(open(f'{D}/lidar_tiles.json')); done=[json.loads(l)['t'] for f in glob.glob(f'{D}/lidar_w*.jsonl') for l in open(f)]
dz=gpd.GeoSeries([box(*T[i]) for i in done],crs=3857).union_all()
zone=gpd.GeoSeries([gpd.read_file(f'{D}/lidar_zone.gpkg').union_all().intersection(dz)],crs=3857).to_crs(32617).union_all()
FE=gpd.read_file(f'{D}/fema/structures.geojson').to_crs(32617)
FE['img_year']=pd.to_datetime(FE.IMAGE_DATE,unit='ms',errors='coerce').dt.year
FE['prod']=pd.to_datetime(FE.PROD_DATE,unit='ms',errors='coerce').dt.strftime('%Y-%m')
FE['res']=FE.OCC_CLS=='Residential'
FE['kind']=np.select([FE.PRIM_OCC=='Manufactured Home',FE.res&FE.PRIM_OCC.isin(['Single Family Dwelling','Multi - Family Dwelling']),FE.res],[1,0,2],3)  # 0 house,1 manufactured,2 residential unclassified,3 non-residential/unclassified
KN=['Residential: single or multi-family','Residential: manufactured home','Residential: type not given','Non-residential or unclassified']
b=gpd.read_file(f'{D}/overture/buildings.gpkg'); bz=b[b.intersects(zone)]
Fz=FE[FE.intersects(zone)].copy().reset_index(drop=True)
L=gpd.read_file(f'{D}/lidar_buildings.gpkg')
def near(src,tgt,r=R):
    j=gpd.sjoin_nearest(src[['geometry']],tgt[['geometry']],how='left',max_distance=r,distance_col='d')
    return j.groupby(level=0).d.min().reindex(src.index)
def overl(src,tgt,buf=3):
    j=gpd.sjoin(src[['geometry']],gpd.GeoDataFrame(geometry=tgt.buffer(buf),crs=tgt.crs),predicate='intersects')
    return np.isin(np.arange(len(src)),j.index.values) if src.index.equals(pd.RangeIndex(len(src))) else src.index.isin(j.index)
Fz['in_fp']=overl(Fz,bz); Fz['in_lidar']=overl(Fz,L,2)
# homes, as on the page
p=gpd.read_file(f'{D}/eval_points.gpkg'); p=p[p.pid.notna()]; p['pid']=p.pid.astype(int)
H=json.load(open(f'{S}/data/homes.json'))
hp=p.set_index('pid').loc[[r[7] for r in H]].reset_index()
hp['grp']=[r[2] for r in H]; hp['cat']=[r[3] for r in H]
hp=gpd.GeoDataFrame(hp,geometry='geometry',crs=p.crs)
hp['d_fe']=near(hp,FE,200).values
jn=gpd.sjoin_nearest(hp[['geometry']],FE[['geometry','kind','img_year']],how='left',max_distance=R).groupby(level=0).first()
hp['fe_kind']=jn.kind.reindex(hp.index); hp['fe30']=hp.d_fe<=R
G=['New units the field team added','Listed homes, occupied or no problem noted','Listed homes, undetermined','Vacant or unlivable (listed and new)']
homes=[]
for i,g in enumerate(G):
    m=hp.grp==i; miss=m&(hp.cat>0)
    homes.append(dict(group=g,n=int(m.sum()),fp=int((m&(hp.cat==0)).sum()),fema=int((m&hp.fe30).sum()),fp_or_fema=int((m&((hp.cat==0)|hp.fe30)).sum()),
        missed=int(miss.sum()),fema_finds_missed=int((miss&hp.fe30).sum()),fema_finds_neither=int((m&(hp.cat==2)&hp.fe30).sum()),
        fema_res=int((m&hp.fe30&(hp.fe_kind<=2)).sum()),
        any3=int((m&((hp.cat<=1)|hp.fe30)).sum())))
# overlap between sources (in zone)
ov=dict(n_fema=len(Fz),fema_in_fp=int(Fz.in_fp.sum()),fema_in_lidar=int(Fz.in_lidar.sum()),n_fp=len(bz),
        fp_in_fema=int(overl(bz.reset_index(drop=True),Fz).sum()),
        kinds={KN[k]:int((Fz.kind==k).sum()) for k in range(4)},
        img_years={str(int(k)):int(v) for k,v in Fz.img_year.value_counts().sort_index().items()},
        prod={k:int(v) for k,v in Fz['prod'].value_counts().items()},
        county_n=len(FE),county_res=int(FE.res.sum()))
# label test: does FEMA's residential label pick out structures that are field homes?
live=hp[hp.grp<=2]; allh=hp
Fz['near_live']=near(Fz,live).notna().values; Fz['near_any']=near(Fz,allh).notna().values
lab={KN[k]:dict(n=int((Fz.kind==k).sum()),near_home=round(float(Fz.near_live[Fz.kind==k].mean()),3)) for k in range(4)}
# search lists: structures 40 m2+ with no county/listed point within 30 m, hit = non-vacant field-added unit within 30 m
pz=p[(p.status!='background')&p.within(zone)]; new=pz.is_new.astype(bool)
listed=pz[~new]; nn=pz[new&(pz.status!='vacant_unlivable')]
def search(src):
    src=src[src.area>=40].reset_index(drop=True)
    orph=src[near(src,listed,R).isna().values].reset_index(drop=True)
    hit=near(orph,nn).notna()
    rec=near(nn.reset_index(drop=True),orph).notna().mean()
    return dict(candidates=len(orph),hits=int(hit.sum()),hit_rate=round(float(hit.mean()),3),recall=round(float(rec),3))
se={'MS/OSM footprints':search(bz),'FEMA, all':search(Fz),'FEMA, residential only':search(Fz[Fz.res]),
    'FEMA, manufactured homes only':search(Fz[Fz.kind==1]),'FEMA, non-residential':search(Fz[~Fz.res])}
# combined rules: drop footprints FEMA calls non-residential; add FEMA-only residential structures
bz2=bz.reset_index(drop=True); nr=Fz[~Fz.res]
bz2['fe_nonres']=overl(bz2,nr,2)
se['Footprints, minus FEMA non-residential']=search(bz2[~bz2.fe_nonres])
comb=gpd.GeoDataFrame(pd.concat([bz2[~bz2.fe_nonres][['geometry']],Fz[(~Fz.in_fp)&Fz.res][['geometry']]]),crs=32617)
se['Footprints + FEMA-only residential, minus FEMA non-residential']=search(comb)
# lidar-only roofs with no home: does FEMA call them anything?
LO=L[~L.in_fp.astype(bool)].reset_index(drop=True); lo=json.load(open(f'{S}/data/lidar_only.json')); LO['cat']=[f[1] for f in lo]
jj=gpd.sjoin(LO[['geometry']],gpd.GeoDataFrame(Fz[['kind']],geometry=Fz.buffer(2),crs=32617),predicate='intersects').groupby(level=0).kind.min()
LO['fe_kind']=jj.reindex(LO.index)
lof={c:dict(n=int((LO.cat==c).sum()),in_fema=int(((LO.cat==c)&LO.fe_kind.notna()).sum()),fema_res=int(((LO.cat==c)&(LO.fe_kind<=2)).sum())) for c in range(4)}
st=dict(homes=homes,overlap=ov,labels=lab,search=se,lidar_only=lof,
        fema_only=int((~Fz.in_fp).sum()),fema_only_near_live=int((~Fz.in_fp&Fz.near_live).sum()),fema_only_res=int((~Fz.in_fp&Fz.res).sum()))
json.dump(st,open(f'{S}/data/fema_stats.json','w'),indent=1); print(json.dumps(st,indent=1))
# map layer + per-home distance
F4=Fz.copy(); F4['geometry']=Fz.geometry.simplify(0.5).to_crs(4326)
out=[]
for g,k,a,y,f,nl in zip(F4.geometry,F4.kind,Fz.area,F4.img_year,F4.in_fp,F4.near_live):
    if g.geom_type!='Polygon': g=max(g.geoms,key=lambda x:x.area)
    out.append([[[round(x,6),round(y_,6)] for x,y_ in g.exterior.coords],int(k),int(round(a)),None if pd.isna(y) else int(y),int(f),int(nl)])
json.dump(out,open(f'{S}/data/fema.json','w'),separators=(',',':'))
Hn=[r[:8]+[None if not np.isfinite(d) else int(round(d)), None if pd.isna(k) else int(k)] for r,d,k in zip(H,hp.d_fe,hp.fe_kind)]
json.dump(Hn,open(f'{S}/data/homes.json','w'),separators=(',',':'))
for r,f in zip(lo,LO.fe_kind): r[6:]=[None if pd.isna(f) else int(f)]
json.dump(lo,open(f'{S}/data/lidar_only.json','w'),separators=(',',':'))
