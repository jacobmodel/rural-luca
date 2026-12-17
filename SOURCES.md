# Data sources

Every input the pipeline reads, with the exact location used for the Martin County, Kentucky run. URLs and
buckets are taken from the pipeline code and `configs/martin_ky.json`. Where a fact could not be confirmed from
code, it is marked **(not confirmed from code)**.

All sources are public. Licences below are as stated by the publishers; check them again before you
redistribute.

| # | Source | Used by step |
|---|---|---|
| 1 | Overture Maps: divisions, buildings, addresses, transportation | 1 `s01_overture.py` |
| 2 | USDOT National Address Database (via Overture addresses) | 1, 4, 6, 7 |
| 3 | Microsoft ML Buildings and OpenStreetMap buildings (via Overture buildings) | 1, 6, 7, 9 |
| 4 | FEMA USA Structures (ORNL) | 2 `s02_fema.py` |
| 5 | Census LUCA address block counts | 3 `s03_census.py`, 7 |
| 6 | Census 2020 TIGER/Line tabulation blocks | 3, 7 |
| 7 | NAIP (USDA) via Microsoft Planetary Computer | 11 `s11_chips.py`, `sample_sheets.py`, optional in 12 |
| 8 | KyFromAbove Phase 3 orthos (3-inch) | 5, 11, 12, 15 |
| 9 | KyFromAbove Phase 3 point cloud (COPC) | 5, 8 |
| 10 | KyFromAbove Phase 3 obliques, exterior orientation and DEM sidecars | 5, 11, `sample_sheets.py` |
| 11 | GeoAI building model weights (opengeos) | 12 `s12_detect.py` |
| 12 | Leaflet and Google Fonts (site only) | `site/index.html` |

## 1. Overture Maps

- **Publisher:** Overture Maps Foundation.
- **Location:** `s3://overturemaps-us-west-2/release/2026-11-18.0/` (anonymous, region `us-west-2`), read with
  pyarrow and filtered on each row's `bbox` struct:
  - `theme=divisions/type=division_area/`, rows with `subtype == 'county'` and `region == 'US-KY'` inside
    `county_search_bbox`. The county polygon is the row whose primary name is `Martin County`.
  - `theme=buildings/type=building/`, columns `id, geometry, sources, subtype, class, height`.
  - `theme=addresses/type=address/`, all columns.
  - `theme=transportation/type=segment/`, columns `id, geometry, subtype, class`.
  - Download box (lon/lat): -82.80, 37.60, -82.30, 38.00.
- **Vintage:** release `2026-11-18.0`.
- **Licence:** ODbL for OpenStreetMap-derived data; CDLA Permissive 2.0 for other data. Attribution:
  "© OpenStreetMap contributors, Overture Maps Foundation". Address rows carry their own source licence (see 2).
  **(Which licence covers which theme was not checked in code; see Overture's attribution page.)**

## 2. USDOT National Address Database (NAD)

- **Publisher:** US Department of Transportation.
- **Location:** read through Overture addresses (1). Each row's `sources` field reads
  `dataset = National Address Database, provider = us_dot, resource = nad, version = 20260930`.
  All 24,214 address rows in the download box come from NAD.
- **Vintage:** NAD version 20260930, as packaged in Overture 2026-11-18.0.
- **Licence:** US public domain (`LicenseRef-Public-Domain-US` in the Overture source field). Credit USDOT NAD.

## 3. Building footprints (Microsoft ML Buildings, OpenStreetMap)

- **Location:** Overture buildings (1). In the Martin download box: 26,796 Microsoft ML Buildings and 1,396
  OpenStreetMap rows.
- **Licence:** as distributed by Overture (1). OpenStreetMap: ODbL, "© OpenStreetMap contributors".
  Credit Microsoft for the ML Buildings footprints. **(Per-dataset licence terms not confirmed from code.)**

## 4. FEMA USA Structures

- **Publisher:** FEMA, built by Oak Ridge National Laboratory (ORNL).
- **Location:** ArcGIS feature service
  `https://services2.arcgis.com/FiaPA4ga0iQKduv3/arcgis/rest/services/USA_Structures_View/FeatureServer/0/query`,
  `where FIPS='21159'`, `outSR=4326`, `f=geojson`, pages of 2,000 ordered by `OBJECTID`.
  Fields: `BUILD_ID, OCC_CLS, PRIM_OCC, SEC_OCC, OUTBLDG, HEIGHT, SQMETERS, PROD_DATE, SOURCE, IMAGE_NAME,
  IMAGE_DATE, VAL_METHOD, POP_MEDIAN, CENSUSCODE`. Street address fields are not requested.
- **Vintage:** Martin rows: 7,883 structures (7,152 `Residential`). Source image dates 2016–2025 (most 2024);
  production dates 2020 and 2026. Downloaded December 2026.
- **Licence:** US federal data. Credit "FEMA USA Structures (ORNL)". **(Licence text not confirmed from code.)**

## 5. Census LUCA address block counts

- **Publisher:** US Census Bureau, Local Update of Census Addresses (LUCA) for the 2030 Census.
- **Location:** `https://www2.census.gov/geo/pvs/luca/21/Census_Address_Block_Counts_22115900000.txt`
  (pipe-delimited: `STATE|COUNTY|TRACT|BLOCK|BLOCK_GEOID|TOTAL_HOUSING_UNITS|TOTAL_GROUP_QUARTERS|
  TOTAL_TRANSITORY_LOCATION|TOTAL_UNITS`, plus `TOTAL` and `UNGEOCODED` rows).
  The state folder `https://www2.census.gov/geo/pvs/luca/<state FIPS>/` lists one file per participating
  government. For a county government the name is `Census_Address_Block_Counts_2<state FIPS><county FIPS>00000.txt`
  (Martin: `2` + `21159` + `00000`; McDowell, WV: `25404700000`). **(The naming rule is inferred from these two
  files, not documented.)**
- **Vintage:** file dated 2026-08-05 in the directory listing.
- **Licence:** US government work, public domain. Credit US Census Bureau.
- A copy is in `data/martin_ky/`.

## 6. Census 2020 TIGER/Line blocks

- **Location:** `https://www2.census.gov/geo/tiger/TIGER2020/TABBLOCK20/tl_2020_21_tabblock20.zip`, filtered to
  `COUNTYFP20='159'`. These carry `HOUSING20` and `POP20` (2020 Census counts).
- **Vintage:** 2020 Census blocks.
- **Licence:** public domain. Credit US Census Bureau.
- **(This download was an inline command in the pilot, now `s03_census.py`; the URL is confirmed from the pilot's
  command log, not from a saved script.)**

## 7. NAIP

- **Publisher:** USDA Farm Service Agency, National Agriculture Imagery Program.
- **Location:** Microsoft Planetary Computer STAC API `https://planetarycomputer.microsoft.com/api/stac/v1`,
  collection `naip`, query `naip:year = 2024`, `naip:state = ky`, search box -82.75, 37.60, -82.20, 38.02
  (chips and model) or -82.70, 37.65, -82.28, 37.98 (sample sheets). Asset `image` (RGBN COG), hrefs signed with
  the `planetary-computer` package. No key needed.
- **Vintage:** 2024 (summer, 60 cm).
- **Licence:** public domain. Credit USDA NAIP.

## 8. KyFromAbove Phase 3 orthoimagery (Kentucky only)

- **Publisher:** Commonwealth of Kentucky, KyFromAbove program. AWS open data: `https://registry.opendata.aws/kyfromabove/`.
- **Location:**
  - Tile index: `https://s3.us-west-2.amazonaws.com/kyfromabove/imagery/orthos/Phase3/TileGrid/kyfromabove_phase3_aerial_5k_grid.gpkg`.
    Its geometries are web mercator; the pipeline overrides the declared CRS with EPSG:3857. Each row has an
    `aws_url`.
  - Tiles: `https://kyfromabove.s3.us-west-2.amazonaws.com/imagery/orthos/Phase3/KY_KYAPED_2023_Season1_3IN/<tile>_2023_Season1_3IN_cog.tif`
    (312 Martin tiles) and `.../KY_KYAPED_2022_Season2_3IN/...` (14 tiles). Read in place through GDAL `/vsicurl/`.
- **Vintage:** 3-inch leaf-off, spring 2023 (and a few 2022 season 2 tiles).
- **Licence:** public domain; credit requested: "KyFromAbove, Commonwealth of Kentucky". The AWS registry lists it
  as "Public Domain with Attribution".

## 9. KyFromAbove Phase 3 point cloud (Kentucky only)

- **Location:**
  - Tiles: `https://kyfromabove.s3.us-west-2.amazonaws.com/elevation/PointCloud/Phase3/N{row:03d}E{col:03d}_LAS_Phase3.copc.laz`,
    5,000 ft tiles in EPSG:3089. `row = 872 - floor(y / 5000)`, `col = floor(x / 5000) - 755` (fitted in the
    pilot against the tile index). Read with PDAL `readers.copc` and a bounds filter.
  - Tile index: `https://s3.us-west-2.amazonaws.com/kyfromabove/elevation/PointCloud/TileGrids/kyfromabove_phase3_pointcloud_5k_grid.gpkg`,
    layer `phase3_pointcloud_tile_index` (used to skip tiles that do not exist).
- **Vintage:** 2024, about 7 points per m², no building class. **(Collection year from the pilot's notes, not
  checked in code.)**
- **Licence:** as 8.

## 10. KyFromAbove Phase 3 obliques (Kentucky only)

- **Location:**
  - Exterior orientation: `https://kyfromabove.s3.us-west-2.amazonaws.com/imagery/obliques/Phase3/FlightInformationData_GPKG/KY_KYAPED_2023_Season1_3IN_ImageFrameEO.gpkg`,
    read through `/vsicurl/` with a bbox filter (zone bounds padded by 10,000 ft). One row per frame: `ID`, `X, Y, Z`
    (EPSG:3089 ft), `Omega, Phi, Kappa`, flight date and time, camera name and constants (`CamWidthPx`,
    `CamHeighPx`, `CamFocalMm`, `CamCCDResU`, `CamPpxMm`, `CamPpyMm`). 65,440 frames for Martin
    (copy in `data/martin_ky/meta/eo.parquet`).
  - Frames: `https://kyfromabove.s3.us-west-2.amazonaws.com/imagery/obliques/Phase3/<ID>.tif`, for example
    `KY_KYAPED_2023_Season1_3IN/Bwd_2081_35741.tif`. Cameras `Fwd`, `Bwd`, `Left`, `Right` (and nadir `Color`, not used).
  - DEM sidecar per frame: `https://kyfromabove.s3.us-west-2.amazonaws.com/imagery/obliques/Phase3/<ID>.json`
    (`lowerLeftX`, `lowerLeftY`, `cellSize`, `value` grid), used for the ground height under a spot.
  - Frame boundary layers (looked at in the pilot, not used by the pipeline):
    `.../FlightInformationData_GPKG/KY_KYAPED_<2022_Season2|2023_Season1|2023_Season2|2024_Season1>_3IN_ImageFrameBoundary.gpkg`
    (copies in `data/martin_ky/meta/`).
  - Project metadata: `https://s3.us-west-2.amazonaws.com/kyfromabove/imagery/obliques/Phase3/Metadata/KYSW_Obliques_KYAPED_Project_Metadata.xml`.
- **Vintage:** flights 2023-02-04 to 2023-04-13 (2023 season 1), 3-inch, leaf-off.
- **Licence:** as 8.
- To find other places with public obliques, see `docs/oblique_inventory.md`.

## 11. GeoAI building model

- **Publisher:** opengeos (GeoAI project, `https://github.com/opengeos/geoai`).
- **Location:** `https://huggingface.co/giswqs/geoai/resolve/main/building_footprints_usa.pth` (Hugging Face
  repo `giswqs/geoai`). Loaded into torchvision `maskrcnn_resnet50_fpn(num_classes=2)`. `run.sh` downloads it to
  `models/` (not committed).
- **Licence:** MIT. Credit "GeoAI by opengeos".

## 12. Site libraries

- Leaflet 1.9.4 from `cdnjs.cloudflare.com` (BSD-2-Clause). Fonts Instrument Sans and Sofia Sans Condensed from
  Google Fonts (SIL Open Font License).

## Imagery that is not stored in the repo

Chips, review panels, sprite sheets and basemap tiles are derived from sources 7, 8 and 10 and are not committed.
To make them again for Martin from the shipped results:

1. Create the output folders and copy the shipped files into the places the pipeline expects
   (see the table in `data/martin_ky/README.md`), or run the pipeline from the start.
2. Image chips (six 60 m views per spot): `./run.sh configs/martin_ky.json chips`. This needs
   `work/cand_*.csv`, `data/meta/ortho_index.gpkg` and `data/eo.parquet`, and reads NAIP, ortho and oblique
   frames over HTTP. About 2,600 spots, about 200 MB of webp.
3. Review panels (chips with overlays) and AI-check batches: `./run.sh configs/martin_ky.json review`.
4. Basemap tiles from the ortho: `./run.sh configs/martin_ky.json basemap` (85 sheets, about 40 MB of webp,
   read from the COGs' overviews).
5. Sprite sheets and site data: `./run.sh configs/martin_ky.json site`.
