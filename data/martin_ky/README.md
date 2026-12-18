# Martin County, Kentucky: pilot results

Results of the pilot run (December 2026). All inputs are public (see `../../SOURCES.md`), so exact coordinates
are included. Address points carry the house number and street from the National Address Database.

Conventions:
- Distances are in metres. Distance columns come from a nearest-neighbour search with a cap (200 m unless
  noted). An empty value (NaN) means nothing was found within the cap.
- `x`, `y` columns are EPSG:3089 (Kentucky Single Zone, US survey feet).
- Keys: `a<i>` = row `i` of `addr_scored2.gpkg`; `b<i>` = row `i` of `bldg_scored2.gpkg`; `l<i>` = row `i` of
  `lidar_scored.gpkg`; `e<n>` = FEMA structure number `n` (see `fema_keymap.csv`). Row numbers start at 0 in file
  order.
- "Footprint" = a Microsoft ML Buildings or OpenStreetMap building from Overture.
- No imagery is stored. See `../../SOURCES.md`, "Imagery that is not stored in the repo".

Pipeline path = where the file sits under `out/martin_ky/` when the pipeline makes it. Copy files there to
rerun later steps without the earlier ones. The AI-check calls need no copying: the `seed` map in
`configs/martin_ky.json` copies them into place before a run, so `python -m rural_luca run 21159 --from review`
rebuilds the worklist from the shipped calls.

The seed map also names calls from the later checks that are not in this folder yet: `tags_calls.csv` and
`loc_calls.csv` (LUCA tagger and its location pass, step `tags`), `unchecked_sample.csv` and
`unchecked_calls.csv` (step `estimate`), `apartments_calls.csv` (step `single_unit`) and `sweep_sample.csv`
(step `sweep`). Until they are added, those steps write new batches and wait for a new check.

| File | Pipeline path | What it is |
|---|---|---|
| `addr_scored2.gpkg` | `work/addr_scored2.gpkg` | Address points in the county, scored |
| `bldg_scored2.gpkg` | `work/bldg_scored2.gpkg` | Footprints 40 m²+ touching the county, scored |
| `lidar_scored.gpkg` | `work/lidar_scored.gpkg` | Lidar roofs, scored (geometry = `data/lidar_roofs.gpkg`) |
| `model_bldg.gpkg` | `work/det/model_bldg.gpkg` | Model buildings, deduplicated |
| `a_model.csv` | `work/det/a_model.csv` | Model result per address with no footprint |
| `e_scored.csv` | `work/det/e_scored.csv` | FEMA residential structures with no address, scored |
| `fema_noaddr.gpkg` | `work/det/fema_noaddr.gpkg` | Their polygons |
| `fema_keymap.csv` | `work/det/fema_keymap.csv` | FEMA key to short key |
| `targets.csv` | `work/det/targets.csv` | Model run points for queue a |
| `blocks_cmp.gpkg` | `data/blocks_cmp.gpkg` | 2020 blocks with LUCA and other counts |
| `blocks_luca_fema.csv` | `work/det/blocks_luca_fema.csv` | The same plus confirmed FEMA structures with no address |
| `Census_Address_Block_Counts_22115900000.txt` | `data/luca/` | LUCA block count file as downloaded |
| `cand_ab.csv`, `cand_a2.csv`, `cand_l.csv`, `cand_e.csv`, `cand_all.csv`, `cand_p.csv` | `work/` | Review queues |
| `sample.csv`, `review.csv` | `work/` | First check: 40 a + 30 b spots and their calls |
| `review_l.csv`, `review_l_keys.json` | `work/review_l.csv`, `work/lrev/keys.json` | Lidar check: 30 l spots |
| `review2_keys.csv`, `review2_calls.csv` | `work/review2/keys.csv`, `work/review2/calls.csv` | Second check: 30 e + 53 m spots |
| `stats.json` | `work/stats.json` | Counts written by step `site` |
| `aicheck_keys.csv`, `aicheck_calls.csv` | `work/aicheck/keys_all.csv`, `work/aicheck/calls_all.csv` | Full AI check: all 909 e + 685 a spots |
| `aicheck_bl_keys.csv`, `aicheck_bl_calls.csv` | `work/aicheck/keys_bl.csv`, `work/aicheck/calls_bl.csv` | Full AI check: all 805 b + 235 l spots |
| `aicheck_p_keys.csv`, `aicheck_p_calls.csv` | `work/aicheck/keys_p.csv`, `work/aicheck/calls_p.csv` | Full AI check: all 589 p spots |
| `adds_keys.csv`, `adds_calls.csv`, `adds_overrides.csv` | `work/aicheck/adds_keys.csv`, `adds_calls_<N>.csv`, `adds_overrides.csv` | Occupancy check of the 384 possible adds |
| `ranked_adds.csv` | `work/aicheck/ranked_adds.csv` | Their review order (step `rank`) |
| `county.gpkg` | `data/county.gpkg` | County polygon (Overture divisions) |
| `zone.gpkg` | `data/zone.gpkg` | Search zone |
| `meta/lidar_tiles.json` | `data/lidar_tiles.json` | Lidar work tiles |
| `meta/ortho_index.gpkg` | `data/meta/ortho_index.gpkg` | KyFromAbove ortho tiles for the county |
| `meta/pc_index_county.gpkg`, `meta/pc_names.json` | `data/meta/pc_index_county.gpkg`, `data/pc_names.json` | KyFromAbove point cloud tiles |
| `meta/eo.parquet` | `data/eo.parquet` | Oblique exterior orientation |
| `meta/obl_*.gpkg` | (not used) | Oblique coverage outlines per season |

## Scored layers

### `addr_scored2.gpkg` (6,098 points, EPSG:32617)
Overture address points (all from USDOT NAD) inside the county polygon.
- `id`: Overture address id. `number`, `street`, `unit`: address as published in NAD.
- `d_fp`: distance to the nearest footprint (any size).
- `d_fe`: distance to the nearest FEMA structure (any class).
- `in_zone`: inside the search zone (100 m from a drivable road or an address point).
- `fe_kind`: `OCC_CLS` of the nearest FEMA structure within 30 m (empty if none).
- `d_li`: distance to the nearest lidar-only roof (a roof with no footprint within 3 m).
- `d_lia`: distance to the nearest lidar roof of any kind.

Queue a = `d_fp` > 30 or empty: 685 points.

### `bldg_scored2.gpkg` (6,335 polygons, EPSG:32617)
Overture footprints of 40 m² or more that touch the county.
- `id`, `subtype`, `class`: from Overture. `src`: `Microsoft ML Buildings` or `OpenStreetMap`.
- `area`: m². `d_addr`: distance to the nearest address point.
- `fe`: `True` if a FEMA residential structure (buffered 2 m) touches it, `False` if only non-residential ones
  do, empty if none (stored as text).
- `d_li`: distance to the nearest lidar roof. `d_fe`: distance to the nearest FEMA structure.

Queue b = `d_addr` > 30 or empty: 805 polygons.

### `lidar_scored.gpkg` (6,463 polygons, EPSG:32617)
Roofs found in the KyFromAbove Phase 3 point cloud (rule in `rural_luca/lidar_worker.py`; scored by step `merge`).
- `area`: m² (count of 1 m cells). `h`: median of the cells' maximum height above ground, m.
- `d_fp`: distance to the nearest footprint (cap 50 m). `d_ad`: to the nearest address point. `d_fe`: to the
  nearest FEMA structure.
- `lonly`: no footprint within 3 m (918 roofs).
- `on_road`: touches a 4 m buffer around a road centreline (Overture segments). Mostly bridges. Flagged only.

Queue l = `lonly` and `area` ≥ 40 and no address within 30 m: 235 roofs.

### `model_bldg.gpkg` (4,719 polygons, EPSG:3089)
GeoAI Mask R-CNN detections on the 3-inch ortho resampled to 0.3 m, from the runs around queue a and queue e
spots. Kept if `score` ≥ 0.5 and area ≥ 20 m². Overlapping detections from neighbouring windows were merged
(lower score dropped if it overlaps a higher one by half the smaller area).
- `score`: model confidence. `area_m2`. `on_fp`: touches a footprint of 40 m²+ (2,072 do not).

### `a_model.csv` (685 rows)
One row per queue a address. First column (unnamed) = row index in `addr_scored2.gpkg`.
- `dmo`: distance (m) to the nearest model building within 30 m that does not touch a 40 m²+ footprint.
- `mscore`: its score. `model`: one was found (347).
- `mo`: model only, no lidar roof and no FEMA structure within 30 m either (53; this is queue m).

### `e_scored.csv` (909 rows) and `fema_noaddr.gpkg`
FEMA `Residential` structures in the county with no address point within 30 m (queue e).
- `key`: `e` + FEMA `BUILD_ID`. `ekey`: short key `e1`...`e909` used in the queues and site.
- `BUILD_ID`, `SQMETERS`, `VAL_METHOD`, `IMAGE_DATE` (ms since 1970): from FEMA.
- `d_fp`: distance (m) to the nearest footprint of 40 m²+ (cap 100 m). `d_li`: to the nearest lidar roof (cap
  100 m). `d_ad`: to the nearest address point (cap 200 m).
- `mscore`: highest model score touching the structure buffered by 3 m.
- `fp`, `lidar`: `d_fp` / `d_li` ≤ 3 m. `model`: a model building touches it.
- Confirmed (`fp` or `lidar` or `model`): 751.

`fema_noaddr.gpkg` (EPSG:3089) holds the polygons with `key`, `BUILD_ID`, `SQMETERS`, `VAL_METHOD`,
`IMAGE_DATE`. `fema_keymap.csv` maps `key` to `ekey`.

### `targets.csv` (685 rows)
Points the model was run on for queue a. `key` = `t` + address id; `x`, `y`.

## Census comparison

### `blocks_cmp.gpkg` (445 blocks, EPSG:4326)
2020 TIGER/Line blocks for the county (all original `*20` columns, including `HOUSING20` and `POP20`) plus:
- `TOTAL_HOUSING_UNITS`, `TOTAL_GROUP_QUARTERS`, `TOTAL_UNITS`: from the LUCA file, by block.
- `luca`: LUCA housing units in the block. `hu2020`: = `HOUSING20`.
- `nad`: address points in the block (all Overture address points in the download box that fall in a block;
  6,102 in all, 4 more than the county-clipped 6,098).
- `fp40`: footprints 40 m²+ whose centroid is in the block. `fema_res`: FEMA residential structures whose
  centroid is in the block.

### `blocks_luca_fema.csv` (445 rows)
`blocks_cmp.gpkg` without geometry, plus:
- `e_all`: queue e structures in the block. `e_conf`: those confirmed. `e_nofp`: confirmed but not by a footprint.
- `gap_nad` = `nad` - `luca`. `gap_plus` = `nad` + `e_conf` - `luca`.

Excess over LUCA = sum of positive gaps: 1,390 for `gap_nad`, 2,118 for `gap_plus`.

### `Census_Address_Block_Counts_22115900000.txt`
The LUCA file as published (pipe-delimited). Block rows plus a `TOTAL` row (5,162 housing units) and an
`UNGEOCODED` row (154).

## Review queues

### `cand_*.csv`
Columns `key`, `x`, `y` (EPSG:3089). The point is the address point (a), the footprint's representative point
(b), the roof's representative point (l) or the FEMA polygon's representative point (e).
- `cand_ab.csv`: a and b spots whose nearest match is more than 30 m away (1,294).
- `cand_a2.csv`: a and b spots with no match within the 200 m search radius (196).
- `cand_l.csv`: queue l (235). `cand_e.csv`: queue e, keyed `e1`...`e909` (909).
- `cand_all.csv`: `cand_ab` + `cand_a2` + `cand_l` (1,712).
- `cand_p.csv`: queue p, keyed `p` + the row of `addr_scored2.gpkg` (589): address points with a footprint within
  30 m whose nearest FEMA structure within 30 m is not residential, or that have none. Extra column `fe_kind`
  (that structure's FEMA `OCC_CLS`, `Unclassified`, or `none`).

Queue m has no file of its own: it is the a keys with `mo` = true in `a_model.csv`.

## Checks

### `sample.csv` and `review.csv` (first check)
`sample.csv`: 40 queue a spots and 30 queue b spots drawn at random (seed 7) inside the search zone.
- `sid`: `A01`...`A40`, `B01`...`B30`. `kind`: `addr_no_fp` or `bldg_no_addr`. `key` = `sid`. `x`, `y`.
- a rows: `d_fp`, `d_fe`, `fe_kind` as in `addr_scored2`. b rows: `area`, `src`, `fe`, `d_addr` as in
  `bldg_scored2`.

`review.csv`: calls made by the AI session that ran the pilot, from contact sheets (`experiments/martin_ky_pilot/sample_sheets.py`).
- `call`: a spots `dwelling` (17), `unclear` (7) or `none` (16, no home within 30 m); b spots `likely home` (11),
  `unclear` (9), `non-home` (5) or `no building` (5).
- `naip`, `ortho`, `oblique` (filled for the 17 dwellings and a few other a spots): how well each view showed
  the structure: `clear`, `partial`, `no`, `no-coverage`.
- `fema_or_fp` (a spots, mostly dwellings): whether a FEMA structure marked the spot (`FEMA`) or nothing did
  (`neither`).
- `note`: short description.

### `review_l.csv` and `review_l_keys.json` (lidar check)
30 queue l spots (seed 11). `sid` `L01`...`L30`, `key`, `call` (`home` 13, `non-home` 7, `no building` 6,
`unclear` 4), `note`.

### `review2_keys.csv` and `review2_calls.csv` (second check)
30 random queue e spots (seed 11) and all 53 queue m spots, checked by a separate AI checker with
`prompts/ai_check.md`.
- `review2_keys.csv`: `key`, `label` (the question shown on the panel).
- `review2_calls.csv`: `key`, `call` (`home`, `likely home`, `unclear`, `non-home`, `no building`),
  `model_outline` (m spots: `building` or `not a building`), `best_view` (`ortho`, `oblique`, `naip`), `note`.

Homes or likely homes: e 15/30, m 20/53.

## Other

### `stats.json`
Counts written by step `site`: `addr.n` and `addr.cat` (address points by what is within 30 m: footprint; else FEMA;
else lidar-only roof; else nothing), `cand` (spots with chips per queue), `model_only`, `model_bldg` (model
buildings not on a footprint), `review` (spots with a call), `lidar` (roofs: total, on a footprint, lidar-only,
lidar-only within 30 m of an address), `bld` (footprints 40 m²+: total, no address, of those with a lidar roof
within 5 m, with a FEMA structure within 15 m; all with a lidar roof within 5 m).

### `county.gpkg`, `zone.gpkg`
County polygon from Overture divisions (EPSG:4326, `id` = Overture id). Search zone: 100 m around drivable road
segments and address points, clipped to the county (EPSG:3089).

### `meta/`
- `lidar_tiles.json`: 2,453 work tiles `[x0, y0, x1, y1]`, 1,250 ft squares in EPSG:3089 that touch the zone.
  Lidar output lines refer to tiles by their position in this list.
- `ortho_index.gpkg`: KyFromAbove Phase 3 ortho tiles touching the county (`tilename`, `key`, `aws_url`, `size`
  in bytes, `wkt`). Web mercator.
- `pc_index_county.gpkg`: Phase 3 point cloud tiles touching the county (`tilename`, `key`, `aws_url`, `size`).
- `pc_names.json`: every Phase 3 point cloud tile name statewide (8,664).
- `eo.parquet`: 65,440 oblique frames near the county: `ID` (path under the obliques prefix), `X`, `Y`, `Z`
  (EPSG:3089 ft), `Omega`, `Phi`, `Kappa` (degrees), `FlightDate`, `FlightTime`, `CamName`, `CamWidthPx`,
  `CamHeighPx`, `CamFocalMm`, `CamCCDResU` (µm), `CamOmegaDg`, `CamPhiDg`, `CamKappaDg`, `CamPpxMm`, `CamPpyMm`.
- `obl_<season>.gpkg`: outline of each oblique season's coverage (`Name`, `Year`, `Season` as published).

## Not included
- Imagery of any kind (chips, panels, basemap tiles, sprite sheets).
- Raw downloads (Overture parquet, FEMA GeoJSON, TIGER zip, statewide tile indexes) and the per-tile lidar JSONL.
  The pipeline downloads them again.
- Raw model detections (`targets_ortho_0.3.gpkg`, `fema_ortho_0.3.gpkg`) and the model pilot sets.
- Model weights.

### `aicheck_keys.csv` and `aicheck_calls.csv` (full AI check)

Every spot in queues a and e, checked by an AI model from the six-view panels with `prompts/ai_check.md`, in
8 batches. Columns of `aicheck_calls.csv`: `key` (`e…` FEMA structure, `a…` address point, as in the queue
files), `call` (`home`, `likely home`, `unclear`, `non-home`, `no building`), `model_outline` (address spots
only: whether the nearest model outline is `building`, `not a building` or `none visible`), `best_view`
(`oblique`, `ortho` or `naip`) and `note` (12 words or fewer). Copy it to `work/aicheck/calls_all.csv` and run
the `aicheck` and `site` steps. Where an earlier check called the same spot, the site and `candidates.csv` show
this call and keep the earlier one as `first_call`. No call has been checked on the ground or against county
records.

### `aicheck_bl_keys.csv` and `aicheck_bl_calls.csv` (full AI check of footprints and lidar roofs)

Every spot in queues b (805 footprints of 40 m² and up with no address point within 30 m) and l (235 lidar roofs
on no footprint map), checked by a second AI model with the b/l section of `prompts/ai_check.md`,
in 6 batches (every 6th key of `keys_bl.csv`). Same columns as `aicheck_calls.csv`; `model_outline` is empty.
Copy it to `work/aicheck/calls_bl.csv` and run the `aicheck`, `site` and `exports` steps. Calls: b 51 home,
88 likely home, 238 unclear, 272 non-home, 156 no building; l 55 home, 40 likely home, 49 unclear, 89 non-home,
2 no building. On the 60 b and l spots an earlier check had called, the two agreed on home or not at 46; this check
was more cautious (11 of the 14 changes moved a home call to unclear or non-home). 94 of the l spots and 4 of the
b spots fall outside the county's 2020 blocks (across the Tug Fork or another county line); step `exports` marks them
"Outside Martin County" and leaves them out of the counts.

### `aicheck_p_keys.csv` and `aicheck_p_calls.csv` (full AI check of address points at non-residential buildings)

Every spot in queue p, checked by a second AI model with the p section of `prompts/ai_check.md`, in 4 batches
(every 4th key of `keys_p.csv`). The question is whether the building the address belongs to is a home; the panel
label does not show FEMA's class. Same columns as `aicheck_calls.csv`; `model_outline` is empty. Copy it to
`work/aicheck/calls_p.csv` and run the `aicheck`, `site` and `exports` steps. Calls: 82 home, 82 likely home,
103 unclear, 216 non-home, 106 no building. By the nearest FEMA structure's class (home includes likely home):

| FEMA class | Points | Home | Unclear | Non-home | No building |
|---|--:|--:|--:|--:|--:|
| Agriculture | 46 | 35 | 10 | 0 | 1 |
| Assembly | 79 | 36 | 13 | 28 | 2 |
| Commercial | 42 | 13 | 10 | 14 | 5 |
| Education | 11 | 3 | 1 | 7 | 0 |
| Government | 67 | 18 | 7 | 40 | 2 |
| Industrial | 6 | 1 | 0 | 5 | 0 |
| Unclassified | 178 | 30 | 26 | 116 | 6 |
| No FEMA structure within 30 m | 160 | 28 | 36 | 6 | 90 |

The 90 "no building" calls with no FEMA structure are footprints over woods, fields and graded pads (old or false
footprints). An apartment building is called a home; it counts as one home per point. The 4,824 address points
whose nearest FEMA structure within 30 m is residential were not checked.

### `adds_keys.csv`, `adds_calls.csv`, `adds_overrides.csv` and `ranked_adds.csv` (review order for the possible adds)

The 384 possible adds (homes or likely homes with no address point within 30 m: 354 FEMA structures, 16 other
footprints, 14 lidar roofs; `adds_keys.csv` has `key`, `x`, `y` in the config's projected CRS) were cut again at
768 px for 60 m (step `adds`) and scored by a second AI model with the occupancy section of
`prompts/ai_check.md`, in 8 batches. `adds_calls.csv` is the 8 batches merged: `key`, `score` (5 lived in, clearly;
4 lived in, probably; 3 a home, use unclear; 2 doubtful; 1 not a home), `type`, `cues`, `concern`.
`adds_overrides.csv` corrects 5 calls made before the prompt had its "new since 2023" rule: e246, e292, e419, e506
and e602 show no building in the 2023 views but one in the 2024 NAIP, so they were placed after the flights and are
scored 3. Copy all three to `work/aicheck/` (calls as `adds_calls.csv`) and run step `rank`.

`ranked_adds.csv` has `key`, `add_rank` (1 = review first), `occupancy_score`, `occupancy_type`, `occupancy_cues`
and `occupancy_concern`; the exports step adds these columns to `candidates.csv` for the possible adds. Ties are
broken by the first call (home before likely home), the number of sources that see a building there, and FEMA's
occupancy class.

| Type | 1 | 2 | 3 | 4 | 5 | All |
|---|--:|--:|--:|--:|--:|--:|
| house | 0 | 12 | 17 | 23 | 29 | 81 |
| mobile home | 0 | 12 | 15 | 16 | 13 | 56 |
| cabin | 0 | 14 | 12 | 4 | 1 | 31 |
| new since 2023 | 0 | 0 | 5 | 0 | 0 | 5 |
| barn | 44 | 5 | 0 | 0 | 0 | 49 |
| garage | 28 | 12 | 0 | 0 | 0 | 40 |
| shed | 23 | 13 | 0 | 0 | 0 | 36 |
| workshop | 12 | 20 | 0 | 0 | 0 | 32 |
| farm building | 13 | 8 | 0 | 0 | 0 | 21 |
| commercial | 7 | 0 | 0 | 0 | 0 | 7 |
| other | 9 | 15 | 1 | 0 | 0 | 25 |
| no building | 1 | 0 | 0 | 0 | 0 | 1 |
| **All** | **137** | **111** | **50** | **43** | **43** | **384** |

Score 2 mixes two kinds: homes that look vacant or derelict (still housing units for LUCA if habitable) and
buildings that could as easily be a garage or shop as a home. Lidar roofs score highest on average (3.6), FEMA
structures lowest (2.3): many FEMA "residential" structures near an addressed house are its outbuildings.

