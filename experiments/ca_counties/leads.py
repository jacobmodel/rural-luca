"""Lead parcels for a county pilot (COUNTY=marin|napa). Needs work/parcels_t.parquet (parcels.py).
Known units on a parcel = the larger of its address points and its Assessor living units.
A: a building (house-size structure, 60 m2 footprint or new lidar roof) but no address point and no Assessor unit.
B: more house-size structures than known units, on a home-type parcel.
C: a state-reported ADU or new-home permit (issued or completed) without a matching address point.
D: a lidar roof (50 m2+) with no footprint and no FEMA structure, on a home-type parcel with a known unit.
F (Napa): an address point marked destroyed by a fire (2017-2020 fires) and no current residential address point:
   the home may not have been rebuilt (a LUCA delete) or may have been rebuilt without a new point.
Home-type parcels: Marin, Assessor single- or multiple-residence, rural, agricultural or farmland, improved;
Napa, any parcel whose Assessor land use names homes (W/n RES or SFRS, single family, dwelling units, mobile homes).
out: work/leads.parquet (one row per parcel and lead type)
usage: COUNTY=napa python leads.py"""
import os, sys
import pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import p, COUNTY

P = pd.read_parquet(p('work', 'parcels_t.parquet')).drop(columns='geometry')
P['known'] = P[['addr_n', 'asr_units']].max(axis=1)
home = P.UseCd.isin(['11', '21', '31', '33', '35']) if COUNTY == 'marin' else (P.asr_units > 0)
L = [P[(P.known == 0) & ((P.house_n > 0) | (P.bld60_n > 0) | (P.lidar_new > 0))].assign(lead='A'),
     P[home & (P.known >= 1) & (P.house_n > P.known)].assign(lead='B'),
     P[((P.adu_permits > 0) & (P.addr_n < 1 + P.adu_permits)) | ((P.new_permits > 0) & (P.addr_n == 0))].assign(lead='C'),
     P[home & (P.lidar_new > 0) & (P.known >= 1)].assign(lead='D')]
if 'fire_n' in P: L.append(P[(P.fire_n > 0) & (P.addr_n == 0)].assign(lead='F'))
X = pd.concat(L); X.to_parquet(p('work', 'leads.parquet'))
print(X.groupby(['lead', 'zone']).size().unstack(fill_value=0))
print('parcels with any lead', X.ain.nunique())
print(X[X.lead == 'A'].use.value_counts().head(8).to_dict())
