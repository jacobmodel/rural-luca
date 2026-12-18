"""Shared settings and helpers for the California county pilots (Marin, Napa).
COUNTY (env, default napa) picks the settings in CFG. R is the run directory (default out/<county>_ca); every script
reads and writes under it. The pilot area is a set of 2020 census tracts, each a named zone."""
import json, os, sys, time
import requests

COUNTY = os.environ.get('COUNTY', 'napa')
R = os.environ.get('R', f'out/{COUNTY}_ca')
U = 32610                     # UTM 10N, metres
FT = 0.3048
_MM = 'https://gis.marinpublic.com/arcgis/rest/services'
_MA = 'https://services6.arcgis.com/T8eS7sop5hLmgRRH/arcgis/rest/services'
_NA = 'https://services1.arcgis.com/Ko5rxt00spOfjMqj/arcgis/rest/services'
_NG = 'https://gis.napa.ca.gov/arcgis/rest/services'
FEMA = ('https://services2.arcgis.com/FiaPA4ga0iQKduv3/arcgis/rest/services/USA_Structures_View/FeatureServer/0',
        'OBJECTID,BUILD_ID,OCC_CLS,PRIM_OCC,SEC_OCC,OUTBLDG,HEIGHT,SQMETERS,PROD_DATE,SOURCE,IMAGE_NAME,IMAGE_DATE,VAL_METHOD,CENSUSCODE')
CFG = {
    'marin': dict(
        name='Marin', fips='06041', apr=['MARIN COUNTY'],
        tracts={'133000': 'Tomales to Point Reyes Station', '132200': 'Inverness and Olema'},
        layers={'addr': (_MA + '/Situs_Address_Points/FeatureServer/0', 'OBJECTID,PropID,Parcel,Unit,UnitCode,AddressType,Jurisdiction,UpdateDate'),
                'parcels': (_MM + '/BaseMap/Basemap/MapServer/13', 'OBJECTID,Prop_ID,UseCd,UseDescription,LivingUnits,Jurisdiction'),
                'yrbuilt': (_MM + '/MarinMap/LAFCO/MapServer/10', 'Prop_ID,ConstructionYear,EffectiveYear,EconomicUnit'),
                'outlines': (_MA + '/Building_Footprints/FeatureServer/0', 'OBJECTID,SourceCode,SourceDateYear,BuildingType'),
                'fema': FEMA},
        ortho=dict(kind='map', url=_MM + '/Orthos/MM_Local_Imagery/MapServer', label='Marin County orthophoto, June 2018 (6-inch)'),
        lidar=dict(kind='raster', dsm=_MM + '/LIDAR/DSM_Harn/ImageServer', dem=_MM + '/LIDAR/DEM_Harn/ImageServer',
                   chm=_MM + '/LIDAR/MARIN_2019_CHM_3FT/ImageServer', year='2019'),
        home_use=['11', '21', '31', '33', '35']),
    'napa': dict(
        name='Napa', fips='06055', apr=['NAPA COUNTY'],
        tracts={'201800': 'Pope Valley and Lake Berryessa', '201403': 'Eastern hills (Wooden and Capell valleys)'},
        layers={'addr': (_NA + '/Addresses_Main_All/FeatureServer/0', 'objectid,addresstype,addressuse,addresspnttyp,status,unitid,buildingid,community,municipality'),
                'parcels': (_NA + '/Napa_County_Public_Parcels/FeatureServer/1',
                            'OBJECTID,ASMT,ASMTWithDash,asmt_status,Jurisdiction,Landuse1,LandUseDescription,Condo_Status,Acres,ManufacturedHomes,'
                            'HomeOwnersExemption,BuildingCount,MultipleStructures,Building_Size_SqFt,YearBuilt,AllStructures_YearsBuilt,UnitCount,'
                            'DwellingUnitsCount,NumUnitsResidential,BedroomsCount'),
                'outlines': (_NA + '/BuildingFootprint_Public/FeatureServer/0', 'OBJECTID,NUMSTORIES,BLDGHEIGHT,FEATURECODE,last_edited_date,Status'),
                'fema': FEMA},
        ortho=dict(kind='image', url=_NG + '/OrthoImagery/NapaCountyTiles2025/ImageServer', label='Napa County orthophoto, 2025'),
        lidar=dict(kind='ept', ept='https://s3-us-west-2.amazonaws.com/usgs-lidar-public/CA_NorthCoastRanges_2_B23/ept.json', year='2023'),
        home_use=None),
}[COUNTY]
TRACTS = CFG['tracts']
S = requests.Session(); S.headers['User-Agent'] = 'rural-luca/1.0'


def p(*a):
    """Path under R."""
    return os.path.join(R, *a)


def get(url, params, binary=False, tries=5):
    for i in range(tries):
        try:
            r = S.get(url, params=params, timeout=180); r.raise_for_status()
            if binary:
                if r.headers.get('content-type', '').startswith(('application/json', 'text/')): raise RuntimeError(r.text[:200])
                return r.content
            j = r.json()
            if 'error' in j: raise RuntimeError(j['error'])
            return j
        except Exception as e:
            print('retry', i, url.split('/rest/services/')[-1], e, file=sys.stderr); time.sleep(2 + 3 * i)
    raise SystemExit('failed ' + url)


def post(url, data, tries=5):
    for i in range(tries):
        try:
            r = S.post(url, data=data, timeout=180); r.raise_for_status(); j = r.json()
            if 'error' in j: raise RuntimeError(j['error'])
            return j
        except Exception as e:
            print('retry', i, url.split('/rest/services/')[-1], e, file=sys.stderr); time.sleep(2 + 3 * i)
    raise SystemExit('failed ' + url)


def area_rings(simp=0.0005):
    """The pilot area as an Esri polygon in WGS84, for spatial queries."""
    import geopandas as gpd
    a = gpd.read_file(p('data', 'area.geojson')).geometry.union_all().simplify(simp)
    rings = []
    for q in getattr(a, 'geoms', [a]):
        rings.append([list(c) for c in q.exterior.coords]); rings += [[list(c) for c in i.coords] for i in q.interiors]
    return json.dumps({'rings': rings, 'spatialReference': {'wkid': 4326}})


_FOCUS = None


def view_box(g, ain=None):
    """Square view around a parcel geometry (UTM): the parcel's bounding square plus 15 m a side, 90 to 320 m wide.
    A parcel wider than the view is framed on its structures and address points instead (work/focus.json, sample.py)."""
    global _FOCUS
    x0, y0, x1, y1 = g.bounds; cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    h = max(min(max(x1 - x0, y1 - y0) / 2 + 15, 160), 45)
    if ain is not None and h >= 160:
        if _FOCUS is None: _FOCUS = json.load(open(p('work', 'focus.json'))) if os.path.exists(p('work', 'focus.json')) else {}
        if ain in _FOCUS: cx, cy = _FOCUS[ain]
    return (cx - h, cy - h, cx + h, cy + h)


def focus(g, pts, w, half=140):
    """Centre for a 320 m view of a large parcel: of the windows centred on each point, the one holding the most
    weight; then the middle of the points inside it. pts: [(x, y)], w: weights. None if no points."""
    import numpy as np
    if not len(pts): return None
    P = np.asarray(pts, float); W = np.asarray(w, float)
    inside = (np.abs(P[:, None, 0] - P[None, :, 0]) <= half) & (np.abs(P[:, None, 1] - P[None, :, 1]) <= half)
    i = int(np.argmax(inside.astype(float) @ W)); q = P[inside[i]]
    return [float((q[:, 0].min() + q[:, 0].max()) / 2), float((q[:, 1].min() + q[:, 1].max()) / 2)]


def ortho(b, px=1024, sr=U):
    """County orthophoto over box b (in sr) as a px x px RGB image."""
    from PIL import Image
    import io
    o = CFG['ortho']; q = dict(bbox=','.join(map(str, b)), bboxSR=sr, imageSR=sr, size=f'{px},{px}', f='image')
    if o['kind'] == 'map': raw = get(o['url'] + '/export', dict(q, format='jpg', layers='show:0', transparent='false'), binary=True)
    else: raw = get(o['url'] + '/exportImage', dict(q, format='jpgpng', interpolation='RSP_BilinearInterpolation', noData='0'), binary=True)
    return Image.open(io.BytesIO(raw)).convert('RGB')
