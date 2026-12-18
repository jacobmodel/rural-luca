"""Pilot area: the 2020 census tracts in common.TRACTS (land only), each a zone.
Needs $R/dl/tl_2020_06_tract.zip (TIGER 2020 tracts, California). Writes $R/data/area.geojson and zones.geojson.
usage: COUNTY=napa python area.py"""
import os, sys
import geopandas as gpd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import p, U, TRACTS, CFG

os.makedirs(p('data'), exist_ok=True); os.makedirs(p('work'), exist_ok=True)
t = gpd.read_file(f"zip://{p('dl', 'tl_2020_06_tract.zip')}", where=f"COUNTYFP='{CFG['fips'][2:]}'")
t = t[t.TRACTCE.isin(TRACTS)].to_crs(4326)
assert len(t) == len(TRACTS), t.TRACTCE.tolist()
t['zone'] = t.TRACTCE.map(TRACTS)
t[['TRACTCE', 'zone', 'geometry']].to_file(p('data', 'zones.geojson'), driver='GeoJSON')
gpd.GeoDataFrame({'name': ['pilot area']}, geometry=[t.union_all()], crs=4326).to_file(p('data', 'area.geojson'), driver='GeoJSON')
print('pilot area', round(t.to_crs(U).area.sum() / 1e6, 1), 'km2', t.zone.tolist())
