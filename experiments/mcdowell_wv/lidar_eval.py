import sys, json, glob, numpy as np, pandas as pd, geopandas as gpd
from shapely.geometry import shape
D=sys.argv[1]
rows=[]; errs=0
for f in glob.glob(f'{D}/lidar_w*.jsonl'):
    for l in open(f):
        d=json.loads(l)
        for b in d.get('b',[]): rows.append(dict(geometry=shape(b['g']),area=b['a'],height=b['h']))
L=gpd.GeoDataFrame(rows,crs=3857).to_crs(32617); L['lid']=range(len(L))
from shapely.geometry import box
T=json.load(open(f'{D}/lidar_tiles.json')); done=[json.loads(l)['t'] for f in glob.glob(f'{D}/lidar_w*.jsonl') for l in open(f)]
dz=gpd.GeoSeries([box(*T[i]) for i in done],crs=3857).union_all()
zone=gpd.GeoSeries([gpd.read_file(f'{D}/lidar_zone.gpkg').union_all().intersection(dz)],crs=3857).to_crs(32617).union_all()
tiles_done=sum(1 for f in glob.glob(f'{D}/lidar_w*.jsonl') for _ in open(f))
print('lidar buildings',len(L),'tiles',tiles_done, 'area median',L.area.median().round(0))
p=gpd.read_file(f'{D}/eval_points.gpkg'); p=p[(p.status!='background')]
p=p[p.within(zone)]
b=gpd.read_file(f'{D}/overture/buildings.gpkg')
b=b[b.intersects(zone)]
# lidar buildings not overlapping any existing footprint (3 m tolerance) = hidden from MS/OSM
j=gpd.sjoin(L[['lid','geometry']], gpd.GeoDataFrame(geometry=b.buffer(3)), predicate='intersects')
L['in_fp']=L.lid.isin(j.lid)
fpj=gpd.sjoin(b[['id','geometry']], L[['geometry']], predicate='intersects'); b['in_lidar']=b.id.isin(fpj.id)
print('existing footprints in zone',len(b),'seen by lidar',round(b.in_lidar.mean(),3),' | lidar bldgs not in MS/OSM', int((~L.in_fp).sum()))
def near(src, tgt, R):
    jj=gpd.sjoin_nearest(src[['geometry']], tgt[['geometry']], how='left', max_distance=R, distance_col='d')
    return jj.groupby(level=0).d.min().reindex(src.index).notna()
p['lid15']=near(p,L,15).values; p['lid30']=near(p,L,30).values
p['fp15']=p.d_bldg<=15; p['fp30']=p.d_bldg<=30
p['any30']=p.lid30|p.fp30
new=p.is_new.astype(bool)
grp={'New units (field-added)':new,'Confirmed occupied (listed)':(p.status=='occupied')&~new,'Listed, no problem noted':(p.status=='presumed_occupied')&~new,
     'Vacant or unlivable (listed)':(p.status=='vacant_unlivable')&~new}
pres={k:dict(n=int(m.sum()),lid15=round(p.lid15[m].mean(),3),lid30=round(p.lid30[m].mean(),3),fp15=round(p.fp15[m].mean(),3),fp30=round(p.fp30[m].mean(),3),any30=round(p.any30[m].mean(),3)) for k,m in grp.items()}
print(json.dumps(pres,indent=1))
nn=p[new&(p.status!='vacant_unlivable')]
print('new non-vacant in zone',len(nn),': lidar-only (no MS/OSM within 30)',int((nn.lid30&~nn.fp30).sum()),' neither',int((~nn.any30).sum()))
# orphan search lists
listed=p[~new]
allbl=gpd.GeoDataFrame(pd.concat([b[['geometry']].assign(src='fp'), L[~L.in_fp][['geometry']].assign(src='lidar')]),crs=32617)
allbl=allbl[allbl.area>=40]
out={}
for nm,src in [('MS/OSM footprints',allbl[allbl.src=='fp']),('Lidar roofs',L[L.area>=40]),('Footprints + lidar-only roofs',allbl)]:
    src=src.reset_index(drop=True)
    dl=gpd.sjoin_nearest(src[['geometry']], listed[['geometry']], how='left', distance_col='d').groupby(level=0).d.min()
    orph=src[dl.reindex(src.index).fillna(1e9).values>30]
    dn=gpd.sjoin_nearest(orph[['geometry']], nn[['geometry']], how='left', max_distance=30, distance_col='d').groupby(level=0).d.min()
    prec=dn.notna().mean()
    rec=near(nn, orph, 30).mean()
    out[nm]=dict(candidates=len(orph), hit_rate=round(float(prec),3), recall=round(float(rec),3))
print(json.dumps(out,indent=1))
L.to_file(f'{D}/lidar_buildings.gpkg')
json.dump(dict(presence=pres, search=out, n_lidar=len(L), n_lidar_only=int((~L.in_fp).sum()), fp_seen=round(float(b.in_lidar.mean()),3),
     new_lidar_only=int((nn.lid30&~nn.fp30).sum()), new_neither=int((~nn.any30).sum()), new_in_zone=len(nn)), open(f'{D}/lidar_stats.json','w'), indent=1)
