# Palmdale, California pilot

Palmdale city plus unincorporated land east to Lake Los Angeles: 221 sq mi, 2,577 blocks, 64,678 housing units
on the Census LUCA list. Public county data and 2023 lidar flag parcels with more homes than addresses; an AI
check of aerial views sorts each flagged parcel, and a second check on the county's 4-inch photo marks the
extra dwelling.

Result (1,071 parcels checked, weighted to the area, only in blocks where the Census count does not already cover
the county records): about 760 homes likely missing and 1,100 more possible. The first check on 60 cm NAIP gave
about 660 and 1,060; the 4-inch re-check changed the call on 385 parcels.

These are the scripts used for the pilot. They are not yet a packaged pipeline like `rural_luca/`: run them
in order, by hand. Data, images and downloads are not included. Sources: `SOURCES.md` at the top of the repo
(entries 16 to 21).

## Setup

- `R` is the run directory (default `out/palmdale_ca`); every script reads and writes under it.
- Python 3.11+ with geopandas, pandas, numpy, shapely, pyproj, requests, rasterio, pystac-client,
  planetary-computer and Pillow. The lidar steps (`lidar_ept.py`, `ndsm.py`) need a Python with PDAL
  (`envs/pdal.yml`), passed to `views.py` as `PDAL_PYTHON`.
- Put the TIGER 2020 California places file at `$R/dl/place06.zip` and the Census LUCA block counts for the
  county at `$R/dl/luca.txt`.

## Run order

```bash
export R=out/palmdale_ca
```

1. Area and public layers
   - `python area.py`: pilot area polygon.
   - `python fetch.py cams outlines parcels permits fema`: county address points, 2020 building outlines,
     parcels, EPIC-LA permits, FEMA structures.
   - `python tiles.py`, then `python lidar_ept.py k N` for k = 0..N-1 (parallel; restartable): 2023 lidar roofs.
2. Leads and sample
   - `python parcels.py`, `python leads.py`, `python sample.py`: per-parcel table, rule leads A to D, the checked
     sample with weights, and `work/batch_all.csv`.
   - `python blocks.py`: block counts, LUCA vs county records.
3. First AI check (60 cm NAIP and lidar)
   - `PDAL_PYTHON=... python views.py <keys.csv> $R/work/views`: three views per parcel.
   - One agent per `work/batch_<N>.csv` with `prompts/ai_check.md`; calls go to `work/calls_<N>.csv`.
   - `python build_site.py`, then `python pack.py views`: page data, sheets and the weighted estimate.
4. County 4-inch imagery and records on the parcel
   - `ALL=1 python county_views.py $R/site/data/parcels.json $R/work/cviews k N`: views of every checked parcel.
   - `python county_base.py`: map basemap sheets.
   - `python apr.py $R/work/apr_a2.csv PALMDALE 'LOS ANGELES COUNTY'`, then `python apr_fix.py ...`: state
     permit report rows, matched to parcels.
   - `ALL=1 python cands.py $R/site/data/parcels.json $R/work/apr_a2_fixed.csv $R/work/cands_all.json`:
     buildings, address points and permits on each parcel.
5. Re-check on the 4-inch photo (this replaced the separate pinpoint pass: `pin_imgs.py`, `pin_batches.py`,
   `prompts/pinpoint.md` and `merge_pins.py` are kept for the record)
   - `python check_imgs.py $R/work/cands_all.json $R/work/cviews $R/work/views $R/chk`
   - `python recheck_batches.py 20`, then one agent per `work/batch2_<N>.csv` with `prompts/recheck.md`;
     calls go to `work/calls2_<N>.csv`. Check every key has one call before going on.
   - `python recheck.py`, then `python cand_ll.py`.
6. Page: `site/index.html` reads `$R/site/data/`, `sheets/`, `cvs/` and `base/`. Serve the folder to view it.

The AI checks cost about 200,000 tokens per batch of 54 parcels.
