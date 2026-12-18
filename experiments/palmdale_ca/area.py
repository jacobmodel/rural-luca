"""Pilot area: the convex hull of five 2020 census places (Palmdale, Desert View Highlands, Lake Los Angeles,
Littlerock, Sun Village), cut to Palmdale city plus the unincorporated Antelope Valley Planning Area (LA County DRP).
Needs $R/dl/place06.zip (TIGER 2020 places, California). Writes $R/data/av_uninc.geojson and $R/data/pd_area.geojson.
usage: R=out/palmdale_ca python area.py"""
import os, requests, geopandas as gpd
R = os.environ.get('R', 'out/palmdale_ca'); U = 32611
DRP = 'https://services.arcgis.com/RmCCgQtiZLDCtblq/arcgis/rest/services/UNINCORPORATED_Areas_by_DRP_Planning_Area/FeatureServer/0/query'
PLACES = ['Palmdale', 'Desert View Highlands', 'Lake Los Angeles', 'Littlerock', 'Sun Village']
r = requests.get(DRP, params=dict(where="AREA_NAME='Antelope Valley Planning Area'", outFields='OBJECTID,AREA_NAME', outSR=4326, f='geojson'), timeout=300)
r.raise_for_status(); open(R + '/data/av_uninc.geojson', 'w').write(r.text)
av = gpd.read_file(R + '/data/av_uninc.geojson').to_crs(U).geometry.union_all()
pl = gpd.read_file(f'zip://{R}/dl/place06.zip').to_crs(U); pl = pl[pl.NAME.isin(PLACES)]
assert len(pl) == len(PLACES), pl.NAME.tolist()
city = pl[pl.NAME == 'Palmdale'].geometry.iloc[0]
hull = pl.union_all().convex_hull.intersection(av.union(city))
gpd.GeoDataFrame({'name': ['hull']}, geometry=[hull], crs=U).to_crs(4326).to_file(R + '/data/pd_area.geojson', driver='GeoJSON')
print('pilot area', round(hull.area / 1e6, 1), 'km2')
