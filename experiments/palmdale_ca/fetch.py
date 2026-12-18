"""Pull the public layers inside the pilot area. No street-name fields are requested.
Writes $R/data/<name>.geojson and .parquet (OUT overrides the folder).
usage: R=out/palmdale_ca python fetch.py cams outlines parcels permits fema"""
import json, os, sys, concurrent.futures as cf
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import geopandas as gpd
from agsq import poly, q, S

B = 'https://services.arcgis.com/RmCCgQtiZLDCtblq/arcgis/rest/services'
LAYERS = {
    'cams': (B + '/eGIS_Addressing_ADDRESS_POINTSv2/FeatureServer/0',
             'OBJECTID,AIN,BldgType,BldgName,UnitType,UnitName,Source,SourceID,MADRank,PropType,LegalComm,UpdateDate'),
    'outlines': (B + '/Countywide_Building_Outlines_(2020)/FeatureServer/0', 'OBJECTID,CODE,BLD_ID,HEIGHT,ELEV,SOURCE,DATE_,STATUS,OLD_BLD_ID,AREA'),
    'outlines_del': (B + '/Countywide_Building_Outlines_(2020)/FeatureServer/1', 'OBJECTID,CODE,BLD_ID,HEIGHT,SOURCE,DATE_,STATUS,AREA,NEW_BLD_ID'),
    'parcels': (B + '/LA_County_Parcels_(Public)/FeatureServer/0',
                'OBJECTID,AIN,UseCode,UseType,UseDescription,DesignType1,YearBuilt1,EffectiveYear1,Units1,Bedrooms1,SQFTmain1,'
                'DesignType2,YearBuilt2,Units2,SQFTmain2,DesignType3,YearBuilt3,Units3,SQFTmain3,DesignType4,Units4,DesignType5,Units5,'
                'Roll_Year,Roll_LandValue,Roll_ImpValue,Roll_HomeOwnersExemp,Roll_ImpBaseYear,ParcelCreateDate,ParcelTypeCode,CENTER_LAT,CENTER_LON'),
    'permits': (B + '/EPIC-LA_Case_History_view/FeatureServer/0',
                'OBJECTID,MODULENAME,CASENUMBER,WORKCLASS_NAME,STATUS,APPLY_DATE,ISSUANCE_DATE,COMPLETE_DATE,EXPIRE_DATE,USE_CURR,USE_STATUS1,'
                'USE_PROPOSED1,USE_STATUS2,USE_PROPOSED2,ACCESSORY_DWELLING_UNIT,JUNIOR_ADU,NEW_DWELLING_UNITS,MAIN_AIN,STAT_CLASS,STRUCT_TYPE_DISP,'
                'DISASTER_LOSS,SPATIALTYPE'),
    'fema': ('https://services2.arcgis.com/FiaPA4ga0iQKduv3/arcgis/rest/services/USA_Structures_View/FeatureServer/0',
             'OBJECTID,BUILD_ID,OCC_CLS,PRIM_OCC,SEC_OCC,OUTBLDG,HEIGHT,SQMETERS,PROD_DATE,SOURCE,IMAGE_NAME,IMAGE_DATE,VAL_METHOD,CENSUSCODE'),
}

def run(name):
    url, fields = LAYERS[name]; g = poly()
    out = f"{os.environ.get('OUT', os.environ.get('R', 'out/palmdale_ca') + '/data')}/{name}.geojson"
    if os.path.exists(out[:-8] + '.parquet'): return print(name, 'exists')
    if os.path.exists(out): return gpd.read_file(out).to_parquet(out[:-8] + '.parquet')
    ids = sorted(q(url, g, returnIdsOnly='true')['objectIds'] or [])
    print(name, len(ids), 'ids', flush=True)
    chunks = [ids[i:i + 500] for i in range(0, len(ids), 500)]
    def get(c):
        return q(url, '', where='1=1', geometry='', objectIds=','.join(map(str, c)), outFields=fields, outSR=4326, f='geojson')['features']
    feats = []
    with cf.ThreadPoolExecutor(6) as ex:
        for i, fs in enumerate(ex.map(get, chunks)):
            feats += fs
            if i % 20 == 0: print(name, len(feats), flush=True)
    json.dump(dict(type='FeatureCollection', features=feats), open(out + '.part', 'w')); os.replace(out + '.part', out)
    gpd.read_file(out).to_parquet(out[:-8] + '.parquet')
    print(name, 'done', len(feats), flush=True)

if __name__ == '__main__':
    for n in sys.argv[1:]: run(n)
