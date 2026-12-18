"""The gap for single-unit housing: apartment buildings taken out of both sides, every block kept.
Apartment units come off the Census list (apartments.official_units if known, else the AI count; an apartment call
with no unit count is taken as 2) and the address points within 15 m of an apartment building come off the homes.
The sample correction for the unchecked points (step estimate) is redone without the sampled points at apartments,
for the N unchecked points less those at apartments, one unit per home, unclear counted as a home.
in:  W/aicheck/apartments_calls_<i>.csv (or apartments_calls.csv): key,call,units,floors,unit_cues,confidence,best_view,
     note; W/aicheck/apartments.gpkg; the unchecked sample calls; site/data/summary.json (bridge, from step exports)
out: W/aicheck/single_unit.json
"""
import json

from .. import estimate
from ..checks import NeedsCalls, calls
from ..rules import unchecked
from .estimate import sample_calls


def run(C):
    import geopandas as gpd, pandas as pd
    S = json.load(open(C.site_dir('data', 'summary.json')))['bridge']; T = S.get('tiers', {})
    W = calls(C, 'apartments_calls_[0-9]*.csv', 'apartments_calls.csv')
    if W is None: raise NeedsCalls('apartments_calls_<i>.csv')
    FP = gpd.read_file(C.w('aicheck', 'apartments.gpkg')).to_crs(C.proj_crs).merge(W, on='key'); print(FP.call.value_counts().to_string())
    APT = FP[FP.call == 'apartment'].copy(); APT['units'] = pd.to_numeric(APT.units, errors='coerce').fillna(2)
    print('apartment buildings', len(APT), 'units', int(APT.units.sum()))
    AD = gpd.read_file(C.w('addr_scored2.gpkg')).to_crs(C.proj_crs)
    AD = AD[AD.within(gpd.read_file(C.d('county.gpkg')).to_crs(C.proj_crs).union_all())]
    ap = set(gpd.sjoin_nearest(AD[['geometry']], APT[['geometry', 'key']], max_distance=15 * C.FT).index) if len(APT) else set()
    U = set(AD.index[unchecked(AD.d_fp, AD.fe_kind)])
    print('address points at apartment buildings', len(ap), '| of them unchecked', len(ap & U))
    smp = sample_calls(C); smp = smp[~smp.ad_index.isin(ap)]
    d, lo, hi = estimate.correction(smp, len(U) - len(ap & U))
    print('sample n', len(smp), 'correction to unchecked non-apartment points', round(d), round(lo), round(hi))
    units = int(APT.units.sum()); maf_su = S['maf'] - units; pts_su = S['homes_at_points'] - len(ap)
    gap = lambda a, c, maf: round(pts_su + c + a - maf)
    out = dict(apt_buildings=len(APT), apt_units=units, apt_points=len(ap), sample_corr=[round(d), round(lo), round(hi)], maf_su=int(maf_su), pts_su=int(pts_su),
               tiers={t: dict(adds=T[t]['adds'], gap=gap(T[t]['adds'], d, maf_su), lo=gap(T[t]['adds'], lo, maf_su), hi=gap(T[t]['adds'], hi, maf_su))
                      for t in ('0', '5', '4', '1') if t in T})
    off = C.apartments.official_units
    if off is not None:
        out['official_units'] = off
        out['tiers_official'] = {t: gap(T[t]['adds'], d, S['maf'] - off) for t in ('0', '5', '4', '1') if t in T}
    json.dump(out, open(C.w('aicheck', 'single_unit.json'), 'w'), indent=1); print(json.dumps(out))
