# rural-luca

Tools for finding homes that are missing from address lists in rural counties, and for comparing local counts
with the Census Bureau's LUCA address counts. It was built and run for one pilot county: Martin County,
Kentucky (December 2026).

The pipeline only uses public data. It compares five sources of "there is a building here". It turns the places
where they disagree into review queues. Each spot in a queue gets six aerial views, and an AI checker looks at
them. A static web page shows the results on a map.

This is research code. It ran once, end to end, for one county. Expect to read and adjust it for another one.

## Contents

- [Method](#method)
- [Martin County results](#martin-county-results)
- [Data sources and credits](#data-sources-and-credits)
- [Running it](#running-it)
- [Running it for a new county](#running-it-for-a-new-county)
- [Runtime and resources](#runtime-and-resources)
- [Outputs](#outputs)
- [Repository layout](#repository-layout)
- [Limits](#limits)
- [Thresholds and logic worth a second look](#thresholds-and-logic-worth-a-second-look)
- [What didn't work](#what-didnt-work)

## Method

### Sources of "a building is here"

1. **Address points.** The USDOT National Address Database (NAD), read from Overture Maps.
2. **Building footprints.** Microsoft ML Buildings and OpenStreetMap, read from Overture Maps.
3. **FEMA USA Structures.** Built by ORNL. Each structure has an occupancy class (`Residential`, etc.).
4. **Lidar roofs.** Detected in the KyFromAbove Phase 3 point cloud (2024, COPC files).
   A 1 m cell counts as roof if most points in it are single returns, 2.5 m or more above ground, with less
   than 1.5 m of height spread. Connected roof cells of 30–3,000 m² become a roof polygon.
   The full rule is in `pipeline/s08_lidar.py`.
5. **An off-the-shelf building model.** GeoAI's `building_footprints_usa.pth` (a torchvision Mask R-CNN), run
   on the KyFromAbove 3-inch ortho, resampled to 0.3 m, in a 154 m window around each spot. A detection counts
   if its score is 0.5 or more and it covers 20 m² or more.

### Review queues

Distances are measured in metres, to the edge of the nearest feature.

| Queue | Spot | Rule |
|---|---|---|
| a | address point | no footprint within 30 m |
| b | footprint 40 m²+ | no address point within 30 m |
| l | lidar roof 40 m²+ | no footprint within 3 m and no address point within 30 m |
| m | address point in queue a | the model finds a building within 30 m (not on a footprint), and there is no lidar roof or FEMA structure within 30 m |
| e | FEMA residential structure | no address point within 30 m |
| p | address point | a footprint within 30 m, but the nearest FEMA structure within 30 m is not residential, or there is none |

For queue e, a structure is "confirmed" if a footprint or lidar roof is within 3 m of it, or a model building
touches it (3 m buffer).

Lidar roofs that touch a 4 m buffer around a mapped road are flagged (mostly bridges). They are sorted last in
the site, not removed.

### Image views

Each spot gets six views, each 60 m across:

- NAIP 2024 (60 cm, summer);
- the KyFromAbove 3-inch ortho (leaf-off, 2023);
- four KyFromAbove 3-inch oblique frames (forward, backward, left, right).

For each oblique view, the pipeline picks the frame where the spot is nearest the centre. It projects the spot
into the frame using the frame's exterior orientation (position and angles) and the ground height from the
frame's DEM sidecar. Each view stores an affine transform from ground to pixel, so the review panels and the
site can draw footprints, FEMA, lidar and model outlines on top.

### AI check

Review panels show the six views with all overlays. A vision-capable model reviews them using the instructions
in `prompts/ai_check.md`. The calls are: home, likely home, unclear, non-home, or no building. Address spots also
get a call on whether the nearest model outline is a real building. The rules are conservative: "home" needs
clear residential cues. In Martin every candidate was checked: queues a and e by one model, b, l and p by a second
AI model with the same views and rules.

### Review order for the possible adds

The first check worked from 256-px views. To sort the possible adds by how likely someone lives there, step `adds`
cuts them again at 768 px for 60 m, close to the photos' native detail (about 790 px for the ortho and 880 for the
obliques), with area-average resampling instead of nearest-neighbour. That alone makes doors, windows, porches and
vehicles much easier to see. Sharpening filters and AI upscaling were not used: they add contrast or invent detail
that is not in the photo. A second AI check scores each add from 5 (lived in, clearly) to 1 (not a home: barn,
garage, shed, workshop), using `prompts/ai_check.md` (occupancy section). Step `rank` sorts by that score, then the
first call (home before likely home), then how many sources see a building there, then FEMA's occupancy class. The
site lists the adds in that order, shows the score and the cues in the viewer, and opens the sharper views in the
zoom box.

### From calls to a worklist

`site/exports.py` (step `exports`) turns the calls into one suggested action per candidate:

- Candidates in queues e, b and l within 15 m of each other are one spot (`spot_id`). One row per spot is
  `primary` (FEMA before footprint before lidar); the others say "Same building as …".
- A home with no address point is a **possible add**; an unclear spot is **look closer**.
- An address point with no home within 30 m is an **E911 point to check**: a possible delete if the Census list
  has a unit there. If a possible add is within 100 m, the point probably belongs to it, and that home becomes a
  **point move** instead of an add.
- Candidates outside the county's 2020 blocks (lidar roofs and footprints just over a county or state line) are
  marked and left out.

Each block then gets: homes at address points (points less those with no home), plus possible adds, minus the
Census units. The county figure is the sum over blocks less the Census units not yet placed in a block.

### LUCA comparison

The Census Bureau's block count file for 2030 LUCA (housing units in its Master Address File, by 2020 block),
2020 Census housing units, address points, footprints of 40 m²+ and FEMA residential structures are counted per
2020 block. The page reports the net difference (address points minus Census housing units, countywide and by
tract), not just the blocks where points are higher, and it counts both lists the same way: address points the
AI check found are not homes come off, FEMA structures it found are homes go on. Gaps of 1–2 in a block are often
a point on the wrong side of a block line.

## Martin County results

- **Addresses.** 6,098 address points; 685 have no footprint within 30 m.
- **Lidar.** 6,463 roofs; 918 are in no footprint dataset.
- **FEMA.** 909 FEMA residential structures have no address point within 30 m. 751 of them are confirmed as a
  building by a footprint, lidar roof or the model.
- **Model.** The model finds a building within 30 m of 347 of the 685 addresses with no footprint. For 53 of
  them, only the model sees a building.
- **AI check.** Every spot in all five queues was AI-checked: 1,594 a and e spots
  (`data/martin_ky/aicheck_calls.csv`), 1,040 b and l spots (`data/martin_ky/aicheck_bl_calls.csv`) and 589 p
  spots (`data/martin_ky/aicheck_p_calls.csv`).

  | Queue | Checked | Home or likely home | Unclear | Not a home |
  |---|---|---|---|---|
  | a: address, no footprint | 685 of 685 | 311 | 66 | 308 (274 no building, 34 other) |
  | e: FEMA residential, no address | 909 of 909 | 405 | 307 | 197 (107 no building, 90 other) |
  | m: address, model-only building (part of a) | 53 of 53 | 13 | 16 | 24 |
  | b: footprint, no address | 805 of 805 | 139 | 238 | 428 (156 no building, 272 other) |
  | l: lidar roof, no footprint or address | 235 of 235 | 95 | 49 | 91 (2 no building, 89 other) |
  | p: address at a building FEMA does not class as residential | 589 of 589 | 164 | 103 | 322 (106 no building, 216 other) |

  In queue e, agreement between sources is the best guide: 185 of the 265 structures that the footprints, lidar
  and model all see are homes (70%), against 17 of the 158 that none sees (11%). In queue a, 277 of the 359
  addresses with a FEMA structure nearby have a home, against 21 of the 308 with nothing within 30 m.
  Most b homes are also FEMA structures, and 55 of the 95 l homes are across the Tug Fork or another county line,
  so b and l add few homes of their own (16 and 14). Two separate AI runs on 83 a and e spots agreed on home or not
  at 67; on 60 b and l spots the second model agreed with an earlier check at 46 and was more cautious. No call has
  been checked on the ground or against county records.

- **Counts.**

  | Count | Martin County |
  |---|---|
  | Census address list, housing units (August 2026) | 5,162 (154 not yet placed in a block) |
  | NAD address points | 6,102 |
  | FEMA residential structures | 7,152 |
  | 2020 Census housing units | 4,792 |

- **Census gap.** On raw counts there are 940 more address points than Census housing units, in all four tracts
  and 9 of 10 block groups. Counted the same way on both sides, block by block:

  | | Housing units |
  |---|---|
  | Census address list (MAF), August 2026 | 5,162 (154 not yet placed in a block) |
  | Homes at address points: 6,102 points less 586 with no home (276 with no footprint, 310 at a footprint that is not a home or where nothing stands) | 5,516 |
  | Possible adds: homes with no address point (354 FEMA structures, 16 other footprints, 14 lidar roofs) | 384 |
  | Likely homes | 5,900 |
  | **Likely homes minus the MAF** | **+738 (about 14%)** |
  | Blocks where the MAF is higher than likely homes | 356 units in 60 blocks |
  | Homes whose address point sits up to 100 m away (point moves, not adds) | 38 (44 points) |

  368 unclear structures are left out, as are second homes sharing one address point and buildings with several
  units; 169 unclear address points are counted as homes, and so are the 4,824 address points at a building FEMA
  classes as residential, which were not checked. 368 of the 384 adds are in blocks where address points already equal or exceed the Census count. This is
  a gap between two lists, not a count of missing housing units; only the Title 13 address list LUCA participants
  receive can confirm it.
- **Review order for the possible adds.** The second look at sharper views scored the 384 adds: 43 clearly lived
  in, 43 probably, 50 a home whose use is unclear, 111 doubtful and 137 probably not a home (mostly garages, sheds,
  barns and workshops near an addressed house). Without the 137 the gap would be about +601. Five structures appear
  only in the 2024 NAIP, so they were placed after the 2023 flights; they are scored 3 (`adds_overrides.csv`).
  Spot checks of the top and bottom of the list held up. A vacant but habitable home still counts as a housing
  unit for LUCA, so a low score means "check first whether it is a home", not "leave it out". The calls are in
  `data/martin_ky/adds_calls.csv` and the order in `ranked_adds.csv`.
- **Downloads.** The `exports` step writes `candidates.csv` (3,223 queue rows, 2,646 spots: suggested action,
  `spot_id` and `primary`, block GEOID as text, coordinates, AI call and note, and source IDs: FEMA `BUILD_ID` with
  occupancy and image date, Overture building and address IDs, NAD UUID, a lidar roof ID; for possible adds, the
review rank, occupancy score, type, cues and concern), `blocks.csv` (348
  blocks with any count; its columns sum to the table above) and `<name>_luca_review.zip`, a GeoPackage in
  EPSG:4326 with candidates, their outlines, blocks and county totals. No street addresses are written. The page
  turns the same numbers into a worklist (possible adds, look closer, E911 points to check, point moves), a
  clickable block layer, a "go to an ID or block" box, and views that open full-screen with zoom.

The result files are in `data/martin_ky/`, described in `data/martin_ky/README.md`.

## Data sources and credits

Full details, with the exact URLs, buckets, versions and licences used, are in [`SOURCES.md`](SOURCES.md).

- **KyFromAbove** (Commonwealth of Kentucky): orthos, obliques and lidar. Public domain; credit requested.
- **NAIP** imagery: USDA Farm Service Agency, via Microsoft Planetary Computer.
- **Overture Maps Foundation**: buildings, addresses, roads, county boundaries. ODbL for
  OpenStreetMap-derived data; CDLA Permissive 2.0 for other data. © OpenStreetMap contributors.
- **FEMA USA Structures**, built by Oak Ridge National Laboratory (ORNL).
- **USDOT National Address Database** (via Overture).
- **US Census Bureau**: LUCA address block counts and 2020 TIGER/Line blocks.
- **GeoAI** building model, by opengeos: MIT licence.

## Running it

### Install

```bash
python -m venv venv && . venv/bin/activate
pip install -r requirements.txt --extra-index-url https://download.pytorch.org/whl/cpu
# the lidar step needs PDAL's Python bindings, from conda-forge:
micromamba create -f envs/pdal.yml
export PDAL_PYTHON=$(micromamba run -n rural-luca-pdal which python)
```

Pinned versions are the ones the pilot used (Python 3.13 for the main environment, 3.12 for PDAL).

### Run

```bash
./run.sh configs/martin_ky.json                 # every step, in order
./run.sh configs/martin_ky.json chips review     # only some steps
```

Outputs go to `out_dir` from the config (`out/martin_ky/`). Steps skip work that is already done where they can,
so a stopped run can be restarted.

| Step | Script | What it does |
|---|---|---|
| `overture` | `s01_overture.py` | County outline, buildings, addresses, road segments from Overture |
| `fema` | `s02_fema.py` | FEMA USA Structures for the county |
| `census` | `s03_census.py` | LUCA block count file and 2020 blocks |
| `county` | `s04_county_zone.py` | County polygon; search zone (100 m from a road or address); lidar work tiles |
| `indexes` | `s05_ky_indexes.py` | **KY.** KyFromAbove ortho and lidar tile indexes; oblique exterior orientation |
| `score` | `s06_score.py` | Address points vs footprints vs FEMA |
| `luca` | `s07_luca_cmp.py` | Block-level counts and LUCA comparison |
| `lidar` | `lidar_run.sh` → `s08_lidar.py`, `s08b_lidar_fill.py` | **KY data.** Roofs from the point cloud (longest step) |
| `merge` | `s09_merge_lidar.py` | Lidar vs footprints and addresses; road flag; queue l |
| `cand` | `s10_candidates.py` | Queues a, b, e and p; model targets |
| `detect` | `s12_detect.py` | Downloads the model weights if needed; runs the model around queue a and e spots |
| `model` | `s13_model_merge.py` | Model buildings; queue m; confirms queue e |
| `blocks` | `s14_blocks_fema.py` | LUCA comparison with confirmed FEMA buildings added |
| `chips` | `s11_chips.py` | Six 60 m views per spot (**KY** obliques and ortho) |
| `basemap` | `s15_basemap.py` | **KY.** Web basemap tiles from the 3-inch ortho |
| `review` | `s16_review_sets.py`, `review_panels.py` | Review samples, AI-check batches and panels |
| `aicheck` | `s17_aicheck.py` | Merges the AI-check batches; homes per census block for the site |
| `site` | `site/build_site.py` | Sprite sheets and map data; writes `out/<name>/site/` |
| `review_bl` | `s16_review_sets.py aicheck_bl`, `review_panels.py` | AI-check batches and panels for queues b and l (after `site`) |
| `exports` | `site/exports.py` | Suggested actions, spots, block counts; `candidates.csv`, `blocks.csv`, GeoPackage zip |
| `adds` | `s18_adds.py`, `s11_chips.py hires` | **KY views.** Possible adds at 768 px; review panels, site strips (`site/hires/`), 8 batches |
| `rank` | `s18_adds.py rank`, `site/exports.py` | Review order for the possible adds from the occupancy calls |

The checks themselves are not automated. Give each batch of panels to a vision-capable model with
`prompts/ai_check.md` and save its CSV to `work/aicheck/calls_<N>.csv` (b and l batches: `calls_bl_<N>.csv`; p batches: `calls_p_<N>.csv`).
Then run the `aicheck`, `site` and `exports` steps again. To rebuild the Martin site without redoing the check,
copy `data/martin_ky/aicheck_calls.csv` to `work/aicheck/calls_all.csv` `data/martin_ky/aicheck_bl_calls.csv`
to `work/aicheck/calls_bl.csv` and `data/martin_ky/aicheck_p_calls.csv` to `work/aicheck/calls_p.csv`.
The occupancy check of the possible adds works the same way after the `adds` step: save each batch's CSV to
`work/aicheck/adds_calls_<N>.csv`, then run `rank`. For Martin, copy `data/martin_ky/adds_calls.csv` and
`adds_overrides.csv` into `work/aicheck/`.

Other tools:

- `pipeline/sample_sheets.py` makes contact sheets straight from the source imagery. The pilot's first check
  used these.
- `pipeline/eval/` holds the model pilot: `det_pilot.py`, `det_eval.py`, `det_summary.py` and `det_sheet.py`.
- `pipeline/lidar_watchdog.sh` kills lidar workers that stall on a network read. `lidar_run.sh` restarts them.

View the site with `python -m http.server -d out/martin_ky/site`. The Playwright smoke test is `site/test.js`.

### Network

Every source is read anonymously over HTTPS. No API keys are needed. If your network needs a proxy, set
`HTTPS_PROXY`, and `CURL_CA_BUNDLE` for a custom certificate authority. `run.sh` passes these to GDAL. pyarrow,
PDAL and requests read them too. This is optional.

## Running it for a new county

1. Copy `configs/martin_ky.json` and edit it:
   - `name`, `title`, `state_fips`, `county_fips`, `state_abbr`, `county_name` (as Overture spells it), and
     `overture_region` (`US-XX`);
   - `bbox`: a lon/lat box around the county, used for downloads;
   - `county_search_bbox`: a larger box, used to find the county polygon;
   - `metric_crs`: the UTM zone;
   - `proj_crs` and `proj_unit`: the CRS of the lidar and imagery sources;
   - `census.luca_url` and `census.tiger_blocks_url`: find the LUCA file under
     `https://www2.census.gov/geo/pvs/luca/<state FIPS>/`;
   - `naip.state`, `naip.year` and the NAIP search boxes;
   - `site.map_bounds` and `site.max_bounds`.
2. Replace or skip the Kentucky steps (below).
3. Rewrite the prose in `site/index.html` and the headline figures in `site/<name>_summary.json`. Both are
   written for Martin County. Point `site.summary_json` at the new file.

### Substituting the Kentucky steps

Three inputs exist only in Kentucky: KyFromAbove's 3-inch orthos, its oblique frames with exterior orientation,
and its Phase 3 lidar as COPC tiles with a known tile grid. The code for these is marked **KENTUCKY-SPECIFIC**.
The substitutes below have **not been written or tested**. Steps 5 and 8 stop with a `NotImplementedError` if
the config names another source.

| Kentucky input | Used in | Elsewhere |
|---|---|---|
| Phase 3 lidar (COPC) | `s05`, `s08` | USGS 3DEP lidar from the public `usgs-lidar-public` bucket (Entwine EPT) or the 3DEP COPC tiles. Replace `files()` and the reader in `s08_lidar.py`. `experiments/mcdowell_wv/lidar_bldg.py` ran the same roof rule on 3DEP EPT in West Virginia and is the place to start. Check the collection year and season: older or leaf-on lidar misses newer homes. |
| 3-inch ortho | `s05`, `s11`, `s12`, `s15` | A state or county ortho if one is public. Otherwise NAIP only: set `model.source` to `naip`, skip `basemap`, and the ortho view is left out of the chips. The pilot tried the model on NAIP at 0.6 m (`pipeline/eval/det_pilot.py`). It found 7 of 17 checked homes, against 10 of 17 on the ortho at 0.3 m. |
| Obliques with exterior orientation | `s05`, `obl.py`, `s11`, `sample_sheets.py` | Set `obliques.enabled` to `false`; the chips then have only the nadir views. `docs/oblique_inventory.md` lists the US governments with public obliques. As of December 2026, Kentucky is the only one with statewide downloadable frames. |

## Runtime and resources

The pilot ran on 4 CPU cores with no GPU. Rough times for Martin County (about 600 km²):

| Step | Time |
|---|---|
| Overture, FEMA, Census downloads | minutes |
| Oblique exterior orientation (step 5) | can be slow: a bbox read of a large remote GeoPackage |
| Lidar, 2,453 work tiles, 10 workers | about 2.5 hours; the longest step |
| Model, about 1,600 spots | about 3–5 s per spot on CPU |
| Chips, about 2,600 spots | under an hour |
| Basemap | about half an hour |

Most steps are limited by network reads, not CPU. Disk use for Martin was about 1.1 GB, mostly chips, panels and
downloads.

## Outputs

Under `out/<name>/`:

- `data/`: downloads and first-stage layers (Overture parquet, FEMA GeoJSON, blocks, county, zone, tile indexes,
  per-tile lidar JSONL, `addr_scored.gpkg`, `bldg40_scored.gpkg`, `blocks_cmp.gpkg`, `luca_cmp.json`);
- `work/`: scored layers, queues (`cand_*.csv`), model output (`det/`), chips, review sets and panels, AI-check
  batches and calls, the basemap and `stats.json`;
- `site/`: the static site, with the downloads in `site/data/`.

Image chips, panels, sprite sheets and basemap tiles are made again from the sources, not stored in the
repository. `SOURCES.md` says how.

## Repository layout

```
configs/martin_ky.json      per-county settings
run.sh                      runs the steps in order
pipeline/                   the pipeline (rlconfig.py loads the config)
pipeline/eval/              model pilot and evaluation
site/                       page template, site build, Playwright test, Martin summary figures
prompts/ai_check.md         AI checker instructions
data/martin_ky/             Martin County results (see its README)
docs/                       oblique imagery inventory (US, by government level)
experiments/mcdowell_wv/    earlier McDowell County, WV scripts, kept for the record
envs/pdal.yml               conda environment for the lidar step
SOURCES.md                  every data source, with URLs, vintages and licences
```

## Limits

- **A structure is not a housing unit.** A building may hold several units, or none (garage, shed, empty home).
  FEMA's "residential" class includes outbuildings.
- **An address point is not a home.** NAD includes addresses for empty lots, utilities and duplicates.
- **LUCA counts are units in the Census address list, by block.** They are not structures. The comparison is
  only meaningful in aggregate.
- **The AI check has not been compared with field visits or county records** in Martin. Every queue was
  checked in full, b, l and p by a second model; on b and l it was more cautious than the first. About a third of queue e
  is "unclear", mostly small buildings in woods that could be a cabin or a shed.
- **Most address points at a building were not checked.** The 4,824 whose nearest FEMA structure within 30 m is
  residential count as homes. Some will be at a garage, an empty footprint or a home torn down since, so the count
  may be a little high. Of the 589 that were checked (non-residential or no FEMA structure), 322 had no home.
- **"Lived in" is read from photos.** The occupancy score uses cues such as vehicles, a worn drive and a mowed
  yard, in leaf-off photos from 2023. It cannot see who lives there, and a vacant home is still a housing unit.
- **Second units on one lot are missed.** A home within 30 m of an existing address point counts as found, so a
  second mobile home or unit sharing an address is not flagged.
- **The imagery has dates.** NAIP is from 2024, the ortho and obliques from early 2023, the lidar from 2024. A home
  placed after these flights is not seen. Homes under evergreen canopy or in deep shade are often missed.
- **Kentucky is unusual.** Its public 3-inch obliques and leaf-off ortho did most of the work in telling homes
  from sheds. Without them, only NAIP is left, and NAIP shows homes much less clearly.
- **The model was used off the shelf.** It was not fine-tuned. It marks some gravel pads, roads and vehicles as
  buildings (see the `model_outline` calls).
- **One county.** The thresholds were set on Martin and McDowell and have not been tested elsewhere.

## Thresholds and logic worth a second look

The pilot's thresholds were kept exactly. These are the ones that might need changing:

- **Two footprint sets.** Queue a tests footprints of any size. Queue e's footprint match, and the "not on a
  footprint" test for model buildings, use only footprints of 40 m² or more. So a FEMA structure on a 25 m²
  footprint counts as having no footprint.
- **Different match distances.** A lidar roof matches a footprint at 3 m, but an address at 30 m. A FEMA
  structure is confirmed at 3 m. Distances go to the edge of polygons, so large polygons match more easily.
- **Two address counts.** The block counts include every address point in the download box (6,102). The queues
  use only points inside the county polygon (6,098).
- **Excess over LUCA** (`s07`, `s14`) sums only the blocks where a source beats LUCA. Blocks where LUCA is higher
  are ignored, so it is larger than the net difference (1,390 against 1,094 in Martin's blocks). The site,
  `blocks.csv` and the summary table use the net difference per block, less the ungeocoded units.
- **The road filter** only flags roofs. It uses a 4 m buffer around road centrelines, and the road classes
  include `track`, `service` and `unknown`. It can catch homes right beside a road and miss wide bridges.
- **Lidar sizes.** Roofs of 30 m² and up are kept, but queue l needs 40 m². The roof rule also drops anything
  more than 25 m above ground.
- **Model scoring.** The queue a results use only detections from the queue a run. `model_bldg.gpkg` merges
  both runs. The two can disagree slightly where windows overlap.
- **Chips from one tile.** The NAIP and ortho chips read from a single tile. A spot within 30 m of a tile edge
  gets a cropped, stretched view. The model step mosaics tiles correctly.
- **Oblique frame choice** tests whether a spot falls in a frame with a fixed ground height of 800 ft, before
  reading the real height. In very high or low terrain, it may pick a frame where the spot is off-centre.
- **Hand-fitted constants.** The lidar tile-name offsets (872, 755) and the DEM sidecar row order were found by
  trial against the Kentucky data.

## What didn't work

The pilot started in McDowell County, West Virginia, where a public field survey gave ground truth. Satellite
heat and radar could not tell occupied homes from vacant ones there:

- **Thermal.** Landsat 8/9 thermal scored an AUC of 0.54 for occupied vs vacant (0.5 is chance). ECOSTRESS
  scored 0.52 on night passes. A house is about 2% of a 70 m thermal pixel.
- **Snow.** Sentinel-2 snow on roofs failed: there was too little snow, and 10 m pixels are too coarse.
- **Radar.** Sentinel-1 radar scored 0.53 for occupied vs vacant, and 0.50 for change since 2019. In the steep
  hollows, terrain swamped the signal.

Footprints, FEMA structures and lidar did work, and that is what this pipeline uses. The scripts are in
`experiments/mcdowell_wv/`.

## Licence

The code and documentation in this repository are under the MIT licence (see [`LICENSE`](LICENSE)). The data in
`data/` comes from the public sources listed in [`SOURCES.md`](SOURCES.md) and stays under their own terms and
credit requirements.
