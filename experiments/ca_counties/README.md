# California county LUCA pilots (Napa; Marin started)

The Palmdale pilot's method, made county-configurable (`common.py`, `COUNTY=napa|marin`). Every script reads and
writes under the run directory `$R` (default `out/<county>_ca`).

| Step | Script | Writes |
|---|---|---|
| Pilot area (2020 tracts, each a zone) | `area.py` | `data/zones.geojson`, `area.geojson` |
| County layers + FEMA | `fetch.py` | `data/<layer>.parquet` |
| State housing reports (HCD APR A2) | `apr.py 'NAPA COUNTY'` | `work/apr_a2.csv` |
| Lidar tiles | `lidar_roofs.py tiles` | `data/lidar_tiles.json` |
| Lidar roofs (EPT, PDAL Python) | `lidar_ept.py k N` (N workers) | `data/lidar_w<k>.jsonl` |
| Per-parcel table | `parcels.py` | `work/parcels_t.parquet`, `cams_p`, `outlines_p`, `fema_p`, `permits_p`, `lidar_*` |
| Leads A–D, F | `leads.py` | `work/leads.parquet` |
| Census blocks vs county | `blocks.py` | `work/blocks_cmp.parquet` |
| Checked set, batches | `sample.py` | `work/sample.csv`, `batch_<k>.csv` |
| Views (NAIP, lidar, county photo) | `views.py [workers]` (needs `PDAL_PY` for EPT lidar) | `work/views`, `work/cviews` |
| Numbered buildings | `cands.py` | `work/cands_all.json` |
| AI-check images | `check_imgs.py work/cands_all.json work/cviews work/views chk` | `chk/<key>.jpg` |
| AI check | one agent per batch, `prompts/ai_check_<county>.md` | `work/calls_<k>.csv` |
| Site data | `build_site.py`, `county_base.py` | `site/` (page: `site/index.html`) |

Napa specifics: Assessor homes come from the land-use description ("W/2 SFRS"); address points count when residential
and current, and points marked destroyed by a fire drive rule F (possible deletes or rebuilt homes with no new point).
Marin was dropped after the fetch: its newest public orthophoto is from 2018.
