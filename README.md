# rural-luca

Finds homes missing from address lists in rural Kentucky counties and compares local counts with the Census
Bureau's LUCA address counts. It uses public data only. Five sources say "a building is here": address points,
building footprints, FEMA structures, lidar roofs and a building model. Where they disagree, the spot goes into a
review queue. An AI agent then checks six aerial views of each spot. The result is a LUCA worklist by census
block and a static map site.

Martin County was the pilot (December 2026; results in [`docs/martin_ky.md`](docs/martin_ky.md)). The same code
now runs for any of Kentucky's 120 counties from one command. This is research code. The thresholds were set on
one county.

- [Method](#method)
- [Running a county](#running-a-county)
- [Steps](#steps)
- [Runtime and resources](#runtime-and-resources)
- [Repository layout](#repository-layout)
- [Limits](#limits)
- [Data sources and credits](#data-sources-and-credits)

## Method

**Sources of "a building is here".**
1. Address points: the USDOT National Address Database (NAD), via Overture Maps.
2. Footprints: Microsoft ML Buildings and OpenStreetMap, via Overture Maps.
3. FEMA USA Structures (ORNL), each with an occupancy class.
4. Lidar roofs from the KyFromAbove Phase 3 point cloud. A 1 m cell is roof if most points are single returns,
   2.5 m or more above ground, with under 1.5 m of height spread. Connected roof cells of 30–3,000 m² make a roof
   (`rural_luca/lidar_worker.py`).
5. A building model: GeoAI's `building_footprints_usa.pth` (Mask R-CNN), run on the KyFromAbove 3-inch ortho at
   0.3 m. A detection counts at score 0.5 or more and 20 m² or more.

**Review queues** (`rural_luca/rules.py`). Distances are in metres, to the edge of the nearest feature.

| Queue | Spot | Rule |
|---|---|---|
| a | address point | no footprint within 30 m |
| b | footprint 40 m²+ | no address point within 30 m |
| l | lidar roof 40 m²+ | no footprint within 3 m and no address point within 30 m |
| e | FEMA residential structure | no address point within 30 m |
| p | address point | a footprint within 30 m, and the nearest FEMA structure within 30 m is not residential, or there is none |
| m | queue a address | a model building within 30 m (not on a footprint), no lidar roof or FEMA structure within 30 m |

**Views.** Each spot gets six 60 m views: NAIP (summer), the 3-inch leaf-off ortho, and four 3-inch oblique frames.
For each oblique, the frame with the spot nearest its centre is projected through its exterior orientation and DEM
sidecar (`rural_luca/obl.py`). Each view keeps a ground-to-pixel affine, so overlays can be drawn on it later.

**AI checks.** Each set of panels goes to an AI agent with the instructions in `prompts/`. The steps write the
batches and render the instructions with the county's paths. The agent writes one calls CSV per batch.

| Set | Instructions | Calls | Used by |
|---|---|---|---|
| Queues a, e, b, l, p | `prompts/ai_check.md` | home, likely home, unclear, non-home, no building | the worklist |
| Possible adds: occupancy | `prompts/ai_check.md`, last section | score 1–5 | review order (step `rank`) |
| Possible adds: LUCA tags (final tagging) | `prompts/luca_tags.md` | structure, lived-in 1–5, LUCA action, confidence; location pass | tags and tiers (step `tags`) |
| Unchecked address points, random sample | `prompts/unchecked_sample.md` | call, units, extra homes | estimate with a 95% interval (step `estimate`) |
| Large footprints where the Census list exceeds the points | `prompts/apartments.md` | apartment, units | single-unit gap (step `single_unit`) |

**Worklist** (`rural_luca/worklist.py`). Structure rows within 15 m are one spot; the primary row is FEMA before
footprint before lidar. A home with no address point is a *possible add*. An address point with no home is an
*E911 point to check*, unless a possible add lies within 100 m: then it is a *point move*. Rows outside the
county's 2020 blocks are left out. Per block: homes at address points plus possible adds minus Census units. The
county figure also subtracts the Census units not yet placed in a block. *Tiers* repeat that count using only the
adds tagged as a new unit at each lived-in score.

## Running a county

Install (Python 3.13; the lidar step needs PDAL from conda-forge):

```bash
python -m venv venv && . venv/bin/activate
pip install -r requirements.txt --extra-index-url https://download.pytorch.org/whl/cpu
micromamba create -f envs/pdal.yml
export PDAL_PYTHON=$(micromamba run -n rural-luca-pdal which python)
```

Run any Kentucky county by FIPS code or name. No config file is needed:

```bash
python -m rural_luca plan 21115 --check-remote   # settings, steps, inputs and outputs; a few small checks, no downloads
python -m rural_luca run 21115                   # Johnson County: every default step, in order
./run.sh johnson --from site                     # the same through run.sh, from step site on
python -m rural_luca run 21115 --only buildable sweep --workers 8
python -m pytest tests                           # unit tests, about a second, no network
```

- **What is derived.** `configs/defaults.json` holds the settings for every county. `configs/ky_counties.csv`
  (Census 2020 gazetteer) gives the name and interior point. From these come the UTM zone (16 west of 84° W,
  else 17), the LUCA file address and the output folder `out/<name>_ky/`. The download box comes from the county
  outline (step `overture`). The oblique seasons are those covering the county (step `indexes`). DEM tiles are
  looked up in a cached S3 listing, because their file names carry a year that varies.
- **Overrides.** To change a setting, add `configs/<name>_ky.json` with only the keys that differ (see
  `configs/martin_ky.json`).
- **Restarting.** A step is skipped when its outputs exist. Use `--from STEP`, `--only STEP ...` or `--force` to
  rerun.
- **AI checks.** A step that needs AI calls waits for them. A required check (`aicheck`) stops the run; the
  optional ones (`rank`, `tags`, `estimate`, `single_unit`) are skipped with a note. Give each batch in
  `out/<name>/work/aicheck/` to an AI agent with the matching `PROMPT_<set>.md`, then run again. Steps that
  finish a check refresh the exports.
- **The site.** Serve it with `python -m http.server -d out/<name>/site`; `node site/test.js` checks it. The page
  prose in `site/index.html` and the headline figures (`site.summary_json`) are written for Martin County. The
  wider location views (`data/loc.json`, `loc/`) and the "home gone" views (`data/gone.json`, `gone/`) are
  optional: the pipeline does not make them yet, and the page works without them.
- **Network.** Every source is read anonymously. Proxy and CA bundle come from the environment (`HTTPS_PROXY`;
  `CURL_CA_BUNDLE`, `SSL_CERT_FILE` or `REQUESTS_CA_BUNDLE`).

**Martin County.** `configs/martin_ky.json` reproduces the pilot. It sets the pilot's download box, UTM 17N
(WGS84), single oblique season and lidar file order. Its `seed` copies the shipped AI calls from `data/martin_ky/`
into the output folder, so `python -m rural_luca run 21159 --from review` rebuilds the worklist without a new
check.

## Steps

`python -m rural_luca steps` lists them; `plan` shows each one's state. Paths are under `out/<name>/`; D = `data/`,
W = `work/`.

| Step | Does | Writes |
|---|---|---|
| `overture` | County outline; buildings, addresses, roads in the download box | D/`buildings`, `addresses`, `segments.parquet`, `county_bbox.json` |
| `fema` | FEMA USA Structures for the county (address fields not requested) | D/`fema.parquet` |
| `census` | LUCA block counts; 2020 blocks (statewide TIGER file, cached) | D/`luca/`, `blocks.gpkg` |
| `county` | County polygon; search zone (100 m from a road or address); lidar work tiles | D/`county.gpkg`, `zone.gpkg`, `lidar_tiles.json` |
| `indexes` | KyFromAbove ortho, point cloud and DEM tiles; oblique seasons and frames | D/`meta/`, `pc_names.json`, `eo.parquet` |
| `score` | Address points vs footprints vs FEMA | D/`addr_scored.gpkg`, `bldg40_scored.gpkg` |
| `luca` | Census units, points, footprints, FEMA per block | D/`blocks_cmp.gpkg`, `luca_cmp.json` |
| `lidar` | Roofs from the point cloud: PDAL workers, restarted on failure or stall | D/`lidar_w*.jsonl`, `lidar_done.json` |
| `merge` | Lidar roofs scored; queue l | W/`lidar_scored`, `addr_scored2`, `bldg_scored2.gpkg`, `cand_l.csv` |
| `candidates` | Queues a, b, e, p; model targets | W/`cand_*.csv`, `det/targets.csv` |
| `chips` | Six views per spot, `workers` spots at a time | W/`chips/` |
| `detect` | Model around queue a and e spots (weights downloaded once) | W/`det/*_ortho_0.3.gpkg` |
| `model` | Model buildings merged; queue m; queue e confirmed | W/`det/model_bldg.gpkg`, `a_model.csv`, `e_scored.csv` |
| `blocks` | Confirmed FEMA structures per block | W/`det/blocks_luca_fema.csv` |
| `basemap` | Ortho basemap tiles for the site | W/`basemap/` |
| `review` | AI-check batches and panels, queues a, e, b, l, p | W/`aicheck/batch_*.csv`, `panels/` |
| `aicheck` | Merges the calls; FEMA homes per block | W/`aicheck/calls_all.csv`, `block_homes.csv` |
| `site` | Sprite sheets and map data | `site/` |
| `exports` | Worklist, block table, GeoPackage, bottom line | `site/data/candidates.csv`, `blocks.csv`, `<name>_luca_review.zip` |
| `adds` | Possible adds at 768 px; occupancy and tagger batches | W/`chips_hr/`, `aicheck/adds_*`, `tags_batch_*` |
| `rank` | Occupancy review order | W/`aicheck/ranked_adds.csv` |
| `tags` | LUCA tags; location pass for points 30–60 m away | W/`aicheck/tags.csv` |
| `unchecked` | Random sample of the points counted as homes without a check | W/`aicheck/unchecked_*` |
| `estimate` | Sample scaled to all unchecked points (finite-population interval) | W/`aicheck/unchecked_est.json` |
| `apartments` | Large footprints for the apartment check | W/`aicheck/apartments*` |
| `single_unit` | Gap with apartment buildings out of both sides | W/`aicheck/single_unit.json` |
| `buildable` | Optional. Tiles screened by slope (DEM) and tree cover (WorldCover) | W/`sweep/tiles.parquet` |
| `sweep` | Optional. Model over the kept tiles; buildings nothing else saw | W/`sweep/new.gpkg`, contact sheets |

## Runtime and resources

The pilot ran on 4 CPU cores with no GPU. Martin County covers 600 km², with a 133 km² search zone and about
2,600 spots. Time scales with the search zone and the number of spots.

| Step | Martin |
|---|---|
| `overture`, `fema`, `census`, `indexes` | minutes; the oblique frames are a bbox read of a large remote GeoPackage |
| `lidar` (10 workers) | about 2.5 hours, the longest step |
| `chips` | under an hour |
| `detect` | 3–5 s per spot on CPU |
| `basemap` | about half an hour |
| `review` panels, `site`, `exports` | a few minutes, local |

Most steps wait on the network, not the CPU. Worker counts are `workers` (chips, panels, DEM reads),
`lidar.workers` and `model.threads`. All reads are windows of cloud-optimised files; nothing is downloaded twice.
Statewide files go in `cache/` once for every county: the KyFromAbove indexes and listings, and the TIGER blocks.
A county's outputs take about 1 GB, mostly chips and panels.

## Repository layout

```
rural_luca/                 the package: python -m rural_luca
  config.py                 defaults + county file + derived values
  pipeline.py, __main__.py  step list, runner, plan and remote checks
  steps/                    one module per step, each with run(C)
  geo.py, remote.py         CRS, units and tile grids; network access
  kyfromabove.py, obl.py    KyFromAbove listings and indexes; oblique camera model
  imagery.py, panels.py     image reads; review panels and contact sheets
  rules.py, worklist.py, estimate.py   queue rules; calls to worklist; sample estimator
configs/                    defaults.json, ky_counties.csv, martin_ky.json
prompts/                    instructions for each AI-check set (templates)
site/                       page template, Playwright test, Martin summary figures
data/martin_ky/             Martin County results (see its README)
docs/                       Martin results, oblique imagery inventory
experiments/                McDowell County, WV and Martin pilot scripts, kept for the record
tests/                      unit tests (pytest)
```

## Limits

- **A structure is not a housing unit, and an address point is not a home.** FEMA's residential class includes
  outbuildings; NAD includes empty lots and duplicates. LUCA counts are Census list units by block. The
  comparison means something only in aggregate. It is a gap between two lists, which only the Title 13 address
  list can confirm.
- **AI calls are leads.** In Martin they were not checked against field visits or county records. About a third
  of queue e is unclear, mostly small buildings in woods.
- **Most address points at a building are not checked.** Points whose nearest FEMA structure is residential
  count as homes. Steps `unchecked` and `estimate` measure what that misses, from a random sample.
- **Second units on one lot.** A home within 30 m of an address point counts as found. The tagger's
  "second home on occupied lot" and the location pass catch some of these.
- **Imagery dates.** The ortho and obliques are from one flight season, NAIP from 2024, the lidar from Phase 3.
  Homes placed later, and homes under evergreen canopy, are missed.
- **Kentucky only.** The obliques, the 3-inch ortho and the lidar tile grid come from KyFromAbove. Step
  `indexes` stops for any other source. Elsewhere you would need 3DEP lidar (see
  `experiments/mcdowell_wv/lidar_bldg.py`), NAIP alone (`model.source: naip`) and `obliques.enabled: false`.
  None of this has been tested.
- **Thresholds were set on Martin** and kept exactly. Points worth a second look:
  - Queue a uses footprints of any size; queue e and the model use only those of 40 m² or more.
  - Lidar matches a footprint at 3 m but an address at 30 m.
  - The road flag uses a 4 m buffer.
  - NAIP and ortho chips are read from a single tile, so a spot near a tile edge gets a cropped view.
  - The oblique frame choice first assumes a ground height of 800 ft.
- **Hand-picked or hand-supplied in Martin.** These are set in `configs/martin_ky.json`:
  - the seven apartment blocks;
  - the 300 apartment units used for the single-unit gap;
  - the recheck agreement figures;
  - the findings of the sweep's visual check.

  For a new county the blocks are derived (Census list minus points ≥ 5), the AI unit count is used, and the
  other figures are left out.

The McDowell County, WV experiments that did not work (satellite thermal, snow, radar) are described in
`experiments/mcdowell_wv/README.md`.

## Data sources and credits

Full details, with URLs, vintages and licences, are in [`SOURCES.md`](SOURCES.md).

- **KyFromAbove** (Commonwealth of Kentucky): orthos, obliques, lidar and DEM. Public domain; credit requested.
- **NAIP** imagery: USDA Farm Service Agency, via Microsoft Planetary Computer.
- **Overture Maps Foundation**: buildings, addresses, roads, county boundaries. ODbL for OpenStreetMap-derived
  data; CDLA Permissive 2.0 for other data. © OpenStreetMap contributors.
- **FEMA USA Structures**, built by Oak Ridge National Laboratory.
- **USDOT National Address Database** (via Overture).
- **US Census Bureau**: LUCA address block counts, 2020 TIGER/Line blocks, 2020 gazetteer.
- **ESA WorldCover** 2021 (tree cover, for the optional sweep screen): CC BY 4.0.
- **GeoAI** building model, by opengeos: MIT licence.

The code and documentation are under the MIT licence ([`LICENSE`](LICENSE)). The data in `data/` stays under its
sources' terms.
