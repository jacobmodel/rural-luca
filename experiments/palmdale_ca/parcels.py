"""Per-parcel table for the pilot area: structures vs address points, assessor units and permits.
usage: R=out/palmdale_ca python parcels.py   (AREA overrides $R/data/pd_area.geojson)"""
import geopandas as gpd, pandas as pd, numpy as np
U = 32611
import os
R = os.environ.get('R', 'out/palmdale_ca')
av = gpd.read_file(os.environ.get('AREA', R + '/data/pd_area.geojson')).to_crs(U).geometry.iloc[0]
pa = gpd.read_parquet(R + '/data/parcels.parquet').to_crs(U)
pa = pa[pa.representative_point().within(av)].copy()
pa['asr_units'] = pa[[f'Units{i}' for i in range(1, 6)]].fillna(0).sum(axis=1).astype(int)
pa['ain'] = pa.AIN.astype(str)
P = pa[['ain', 'UseType', 'UseDescription', 'asr_units', 'YearBuilt1', 'Roll_ImpValue', 'Roll_HomeOwnersExemp', 'SQFTmain1', 'geometry']].reset_index(drop=True)
P['parea'] = P.area

def onparcel(g, pt=True):
    gg = g.copy(); gg['geometry'] = gg.geometry.representative_point() if pt else gg.geometry
    j = gpd.sjoin(gg, P[['ain', 'geometry']], how='left', predicate='within')
    return j[~j.index.duplicated()]

cams = gpd.read_parquet(R + '/data/cams.parquet').to_crs(U)
c = onparcel(cams); c['ain_sp'] = c.ain; c['ain'] = c.AIN.where(c.AIN.isin(set(P.ain)), c.ain_sp)
c[['OBJECTID', 'ain', 'ain_sp', 'UnitName', 'Source', 'geometry']].to_parquet(R + '/work/cams_p.parquet')

o = gpd.read_parquet(R + '/data/outlines.parquet').to_crs(U); o = o[o.CODE == 'Building'].copy(); o['area_m2'] = o.area
oj = onparcel(o); gpd.GeoDataFrame(oj[['BLD_ID', 'HEIGHT', 'area_m2', 'ain', 'DATE_']], geometry=o.geometry, crs=U).to_parquet(R + '/work/outlines_p.parquet')

f = gpd.read_parquet(R + '/data/fema.parquet').to_crs(U)
f['res'] = f.OCC_CLS.eq('Residential'); fj = onparcel(f)
gpd.GeoDataFrame(fj[['BUILD_ID', 'OCC_CLS', 'PRIM_OCC', 'SQMETERS', 'IMAGE_DATE', 'res', 'ain']], geometry=f.geometry, crs=U).to_parquet(R + '/work/fema_p.parquet')

pm = gpd.read_parquet(R + '/data/permits.parquet').to_crs(U)
pm['dwell'] = (pm.ACCESSORY_DWELLING_UNIT.eq(1) | pm.JUNIOR_ADU.eq('1') | pm.NEW_DWELLING_UNITS.fillna(0).gt(0))
pm['done'] = pm.STATUS.isin(['Finaled', 'Completed', 'Issued'])
pj = onparcel(pm); pj['ain'] = pj.MAIN_AIN.where(pj.MAIN_AIN.isin(set(P.ain)), pj.ain)
pj[['CASENUMBER', 'WORKCLASS_NAME', 'STATUS', 'ISSUANCE_DATE', 'COMPLETE_DATE', 'ACCESSORY_DWELLING_UNIT', 'JUNIOR_ADU', 'NEW_DWELLING_UNITS', 'dwell', 'done', 'ain', 'geometry']].to_parquet(R + '/work/permits_p.parquet')

agg = lambda df, name, m=None: (df if m is None else df[m]).groupby('ain').size().rename(name)
P = P.set_index('ain')
P = P.join(agg(c, 'addr_n')).join(agg(c, 'addr_units', c.UnitName.notna()))
P = P.join(agg(oj, 'bld_n')).join(agg(oj, 'bld60_n', oj.area_m2 >= 60)).join(oj.groupby('ain').area_m2.max().rename('bld_max'))
P = P.join(agg(fj, 'fema_res', fj.res & (fj.SQMETERS.fillna(0) >= 40)))
P = P.join(agg(pj, 'dwell_permits', pj.dwell & pj.done)).join(pj[pj.dwell & pj.done].groupby('ain').NEW_DWELLING_UNITS.sum().rename('permit_units'))
for k in ['addr_n', 'addr_units', 'bld_n', 'bld60_n', 'fema_res', 'dwell_permits', 'permit_units']: P[k] = P[k].fillna(0).astype(int)
P.reset_index().to_parquet(R + '/work/parcels_t.parquet')
print(len(P), P[['addr_n', 'asr_units', 'bld_n', 'bld60_n', 'fema_res', 'dwell_permits', 'permit_units']].sum().to_dict())
print('cams on no parcel', c.ain.isna().sum(), 'outlines on no parcel', oj.ain.isna().sum(), 'fema res no parcel', (fj.res & fj.ain.isna()).sum())
