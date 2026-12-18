"""Per-parcel table for the pilot area: structures vs address points, Assessor homes and permits.
Inputs: $R/data/{parcels,addr,outlines,fema}.parquet (fetch.py; Marin also yrbuilt), lidar roofs ($R/data/lidar_roofs.jsonl
from lidar_roofs.py, or lidar_w*.jsonl from lidar_ept.py), $R/work/apr_a2.csv (apr.py).
Writes $R/work/{parcels_t,cams_p,outlines_p,fema_p,permits_p,lidar_all,lidar_new}.parquet.
Assessor homes: Marin, the parcel's LivingUnits; Napa, the count in the land-use description ("W/1 RES", "W/2 SFRS",
single family, duplex ...), else the residential unit count on residential uses.
Known address points: Marin, every situs point; Napa, residential points (addressuse R) that are current or alternate.
Napa points marked destroyed by a fire are counted apart (fire_n).
Lidar roofs are "new" when no footprint lies within 2 m and no FEMA structure within 5 m.
usage: COUNTY=napa python parcels.py"""
import glob, json, os, re, sys
import geopandas as gpd, pandas as pd, numpy as np
from shapely.geometry import shape
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import p, U, COUNTY

zones = gpd.read_file(p('data', 'zones.geojson')).to_crs(U)
area = zones.union_all()
pa = gpd.read_parquet(p('data', 'parcels.parquet')).to_crs(U)
pa = pa[pa.representative_point().within(area)].copy()


def napa_units(r):
    d = str(r.LandUseDescription or '').upper()
    m = re.search(r'(\d+)\s*(?:MORE\s*)?(?:RES|SFR)', d)
    if m: return int(m.group(1))
    if 'COMMON AREA' in d: return 0
    for k, n in (('DUPLEX', 2), ('TWO DWELLING', 2), ('THREE DWELLING', 3), ('FOUR DWELLING', 4), ('SINGLE FAMILY', 1), ('CONDO', 1)):
        if k in d: return n
    if re.search(r'APART|MULTI|MANUFACTURED HOME PARK|MOBILE HOME PARK', d):
        return int(np.nanmax([pd.to_numeric(r.NumUnitsResidential, errors='coerce'), pd.to_numeric(r.UnitCount, errors='coerce'), 1]))
    return 0


if COUNTY == 'marin':
    pa['ain'] = pa.Prop_ID.astype(str).str.strip()
    pa['use'] = pa.UseDescription.str.strip(); pa['UseCd'] = pa.UseCd.astype(str).str.strip()
    pa['asr_units'] = pd.to_numeric(pa.LivingUnits, errors='coerce').fillna(0).astype(int)
    yb = gpd.read_parquet(p('data', 'yrbuilt.parquet')).drop(columns='geometry').drop_duplicates('Prop_ID').set_index('Prop_ID')
    pa = pa.drop_duplicates('ain'); pa['year_built'] = pd.to_numeric(yb.ConstructionYear, errors='coerce').reindex(pa.ain).values
else:
    pa['ain'] = pa.ASMTWithDash.astype(str).str.strip(); pa = pa.drop_duplicates('ain')
    pa['use'] = pa.LandUseDescription.str.strip(); pa['UseCd'] = pa.Landuse1.astype(str).str.strip()
    pa['asr_units'] = [napa_units(r) for r in pa.itertuples()]
    yrs = pa.AllStructures_YearsBuilt.fillna('').map(lambda t: [int(y) for y in re.findall(r'(?:18|19|20)\d\d', t)])
    pa['year_built'] = [max(y) if y else np.nan for y in yrs]
z = gpd.sjoin(gpd.GeoDataFrame(geometry=pa.representative_point(), crs=U), zones[['zone', 'geometry']], predicate='within')
pa['zone'] = z[~z.index.duplicated()].zone.reindex(pa.index).values
P = pa[['ain', 'UseCd', 'use', 'asr_units', 'year_built', 'zone', 'geometry']].reset_index(drop=True)
P['parea'] = P.area


def onparcel(g):
    gg = g.copy(); gg['geometry'] = gg.geometry.representative_point()
    j = gpd.sjoin(gg, P[['ain', 'geometry']], how='left', predicate='within')
    return j[~j.index.duplicated()]


c = onparcel(gpd.read_parquet(p('data', 'addr.parquet')).to_crs(U))
if COUNTY == 'marin':
    c['ain_sp'] = c.ain; c['ain'] = c.PropID.where(c.PropID.isin(set(P.ain)), c.ain_sp); c['known'] = True; c['fire'] = False
else:
    c['fire'] = c.status.fillna('').str.contains('Dest'); c['known'] = c.addressuse.eq('R') & c.status.isin(['Current', 'Alternate'])
    c = c.rename(columns={'objectid': 'OBJECTID'})
c[['OBJECTID', 'ain', 'known', 'fire', 'geometry']].to_parquet(p('work', 'cams_p.parquet'))

o = gpd.read_parquet(p('data', 'outlines.parquet')).to_crs(U); o['area_m2'] = o.area
oj = onparcel(o)
gpd.GeoDataFrame(oj[[k for k in ['OBJECTID', 'SourceDateYear', 'BuildingType', 'FEATURECODE', 'area_m2', 'ain'] if k in oj]], geometry=o.geometry, crs=U).to_parquet(p('work', 'outlines_p.parquet'))

f = gpd.read_parquet(p('data', 'fema.parquet')).to_crs(U); f['res'] = f.OCC_CLS.eq('Residential'); fj = onparcel(f)
F = gpd.GeoDataFrame(fj[['BUILD_ID', 'OCC_CLS', 'PRIM_OCC', 'SQMETERS', 'IMAGE_DATE', 'res', 'ain']], geometry=f.geometry, crs=U)
F.to_parquet(p('work', 'fema_p.parquet'))

# lidar roofs, 2019
rows = []
for l in (x for fn in sorted(glob.glob(p('data', 'lidar_roofs.jsonl')) + glob.glob(p('data', 'lidar_w*.jsonl'))) for x in open(fn)):
    r = json.loads(l); rows += [dict(a=b['a'], h=b['h'], geometry=shape(b['g'])) for b in r['b']]
L = gpd.GeoDataFrame(rows, geometry='geometry', crs=U)
L = L[L.within(area.buffer(50))].reset_index(drop=True)
L = gpd.sjoin(L, P[['ain', 'geometry']], predicate='intersects', how='left'); L = L[~L.index.duplicated()].drop(columns='index_right')
L.to_parquet(p('work', 'lidar_all.parquet'))
new = ~L.index.isin(gpd.sjoin(L, o[['geometry']].assign(geometry=o.buffer(2)), predicate='intersects').index)
new &= ~L.index.isin(gpd.sjoin(L, f[['geometry']].assign(geometry=f.buffer(5)), predicate='intersects').index)
LN = L[new & (L.a >= 50)]; LN.to_parquet(p('work', 'lidar_new.parquet'))

# state housing report rows (ADU, single family, mobile home, 2-4 units) with a building permit or completion
A = pd.read_csv(p('work', 'apr_a2.csv'), dtype=str, keep_default_na=False).replace({'NULL': '', 'N/A': '', 'n/a': ''})
A['apn'] = A.APN.map(lambda s: re.sub(r'[^\d-]', '', s)); A['papn'] = A.PRIOR_APN.map(lambda s: re.sub(r'[^\d-]', '', s))
pt = gpd.GeoDataFrame(geometry=gpd.points_from_xy(pd.to_numeric(A.LONGITUDE, errors='coerce'), pd.to_numeric(A.LATITUDE, errors='coerce')), crs=4326).to_crs(U)
j = gpd.sjoin(pt, P[['ain', 'geometry']], how='left', predicate='within'); j = j[~j.index.duplicated()]
A['ain'] = np.where(A.apn.isin(set(P.ain)), A.apn, np.where(A.papn.isin(set(P.ain)), A.papn, j.ain.reindex(A.index).fillna('').values))
A = A[(A.ain != '') & A.UNIT_CAT.isin(['ADU', 'SFD', 'MH', 'SFA', '2 to 4'])]
A['done'] = (A.BP_ISSUE_DT1 != '') | (A.CO_ISSUE_DT1 != '')
A['geometry'] = gpd.GeoSeries(pt.geometry, crs=U).reindex(A.index)
gpd.GeoDataFrame(A.drop(columns=['LATITUDE', 'LONGITUDE']), geometry='geometry', crs=U).to_parquet(p('work', 'permits_p.parquet'))
# one project (tracking id) counts once, even if reported in several years
Ad = A[A.done].drop_duplicates(['ain', 'JURS_TRACKING_ID', 'UNIT_CAT'])

agg = lambda df, name, m=None: (df if m is None else df[m]).groupby('ain').size().rename(name)
P = P.set_index('ain')
P = P.join(agg(c, 'addr_n', c.known)).join(agg(c, 'fire_n', c.fire)).join(agg(oj, 'bld_n')).join(agg(oj, 'bld60_n', oj.area_m2 >= 60))
P = P.join(agg(fj, 'fema_res', fj.res & (fj.SQMETERS.fillna(0) >= 40)))
P = P.join(agg(Ad, 'adu_permits', Ad.UNIT_CAT.eq('ADU'))).join(agg(Ad, 'new_permits', ~Ad.UNIT_CAT.eq('ADU')))
P = P.join(LN.groupby('ain').size().rename('lidar_new'))
# house-size structure: a FEMA residential structure of 60 m2+ on a footprint or a 2019 lidar roof
hl = F[F.res & (F.SQMETERS >= 60)]
on = set(gpd.sjoin(hl, o[['geometry']], predicate='intersects').index) | set(gpd.sjoin(hl, L[['geometry']], predicate='intersects').index)
P = P.join(hl[hl.index.isin(on)].groupby('ain').size().rename('house_n'))
for k in ['addr_n', 'fire_n', 'bld_n', 'bld60_n', 'fema_res', 'adu_permits', 'new_permits', 'lidar_new', 'house_n']: P[k] = P[k].fillna(0).astype(int)
P = P.reset_index(); P.to_parquet(p('work', 'parcels_t.parquet'))
print(len(P), 'parcels', P[['addr_n', 'fire_n', 'asr_units', 'bld_n', 'bld60_n', 'fema_res', 'house_n', 'adu_permits', 'new_permits', 'lidar_new']].sum().to_dict())
print('lidar roofs', len(L), 'new', len(LN), '| addr on no parcel', c.ain.isna().sum(), '| permits matched', len(A), 'done', len(Ad))
