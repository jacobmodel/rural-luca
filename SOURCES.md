# Data sources

Every input the pipeline reads. URLs come from `configs/defaults.json` and the step modules in
`rural_luca/steps/`; county-specific examples are from the Martin County, Kentucky pilot (`configs/martin_ky.json`).
Where a fact could not be confirmed from code, it is marked **(not confirmed from code)**.

All sources are public and read anonymously. Licences below are as stated by the publishers; check them again
before you redistribute.

**Caching.** Statewide files are downloaded once into `cache/` (not committed) and shared by every county:
`cache/kyfromabove/` (ortho and point cloud tile indexes, the DEM key listing, the oblique flight-information
listing and frame boundaries) and `cache/tiger/` (the state's 2020 blocks). Imagery, point clouds and DEMs are
never downloaded whole: they are read in windows from cloud-optimised files.

| # | Source | Used by step |
|---|---|---|
| 1 | Overture Maps: divisions, buildings, addresses, transportation | `overture` |
| 2 | USDOT National Address Database (via Overture addresses) | `overture`, `county`, `score`, `luca` |
| 3 | Microsoft ML Buildings and OpenStreetMap buildings (via Overture buildings) | `overture`, `score`, `luca`, `merge` |
| 4 | FEMA USA Structures (ORNL) | `fema` |
| 5 | Census LUCA address block counts | `census`, `luca` |
| 6 | Census 2020 TIGER/Line tabulation blocks | `census`, `luca` |
| 7 | NAIP (USDA) via Microsoft Planetary Computer | `chips`, `adds`, `unchecked`, `apartments`; `detect` if `model.source` is `naip` |
| 8 | KyFromAbove Phase 3 orthos (3-inch) | `indexes`, `chips`, `detect`, `basemap`, `adds`, `tags`, `unchecked`, `apartments`, `sweep` |
| 9 | KyFromAbove Phase 3 point cloud (COPC) | `indexes`, `lidar` |
| 10 | KyFromAbove Phase 3 obliques, exterior orientation and DEM sidecars | `indexes`, `chips`, `adds`, `unchecked`, `apartments` |
| 11 | GeoAI building model weights (opengeos) | `detect`, `sweep` |
| 12 | Leaflet and Google Fonts (site only) | `site/index.html` |
| 13 | KyFromAbove Phase 3 DEM | `indexes`, `buildable` (optional) |
| 14 | ESA WorldCover 2021 | `buildable` (optional) |
| 15 | Census 2020 gazetteer (counties) | `configs/ky_counties.csv` |
| 16 | LA County eGIS: address points, building outlines 2020, parcels, EPIC-LA permits | Palmdale pilot `fetch.py` |
| 17 | LA County 2023 orthophoto (LARIAC7), from the county's public aerial basemap | Palmdale pilot `county_views.py`, `county_base.py` |
| 18 | USGS 3DEP lidar, CA_LosAngeles_1_B23 (EPT) | Palmdale pilot `lidar_ept.py`, `ndsm.py` |
| 19 | California HCD Housing Element APR, Table A2 | Palmdale pilot `apr.py` |
| 20 | LA County DRP unincorporated planning areas | Palmdale pilot `area.py` |
| 21 | TIGER/Line 2020 places, California | Palmdale pilot `area.py` |

## 1. Overture Maps

- **Publisher:** Overture Maps Foundation.
- **Location:** `s3://overturemaps-us-west-2/release/2026-11-18.0/` (anonymous, region `us-west-2`), read with
  pyarrow and filtered on each row's `bbox` struct:
  - `theme=divisions/type=division_area/`, rows with `subtype == 'county'` and `region == 'US-KY'` inside
    `county_search_bbox` (all of Kentucky). The county polygon is the row whose primary name is the county's
    gazetteer name, for example `Martin County`.
  - `theme=buildings/type=building/`, columns `id, geometry, sources, subtype, class, height`.
  - `theme=addresses/type=address/`, all columns.
  - `theme=transportation/type=segment/`, columns `id, geometry, subtype, class`.
  - Download box (lon/lat): the county outline's bounds, padded by `bbox_pad_deg`. Martin used a fixed box,
    -82.80, 37.60, -82.30, 38.00.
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
  `where FIPS='<county FIPS>'` (Martin: `21159`), `outSR=4326`, `f=geojson`, pages of 2,000 ordered by `OBJECTID`.
  Fields: `BUILD_ID, OCC_CLS, PRIM_OCC, SEC_OCC, OUTBLDG, HEIGHT, SQMETERS, PROD_DATE, SOURCE, IMAGE_NAME,
  IMAGE_DATE, VAL_METHOD, POP_MEDIAN, CENSUSCODE`. Street address fields are not requested.
- **Vintage:** Martin rows: 7,883 structures (7,152 `Residential`). Source image dates 2016–2025 (most 2024);
  production dates 2020 and 2026. Downloaded December 2026.
- **Licence:** US federal data. Credit "FEMA USA Structures (ORNL)". **(Licence text not confirmed from code.)**

## 5. Census LUCA address block counts

- **Publisher:** US Census Bureau, Local Update of Census Addresses (LUCA) for the 2030 Census.
- **Location:** `https://www2.census.gov/geo/pvs/luca/21/Census_Address_Block_Counts_2<state FIPS><county FIPS>00000.txt`;
  Martin: `.../Census_Address_Block_Counts_22115900000.txt`, Johnson (21115): `.../Census_Address_Block_Counts_22111500000.txt`
  (pipe-delimited: `STATE|COUNTY|TRACT|BLOCK|BLOCK_GEOID|TOTAL_HOUSING_UNITS|TOTAL_GROUP_QUARTERS|
  TOTAL_TRANSITORY_LOCATION|TOTAL_UNITS`, plus `TOTAL` and `UNGEOCODED` rows).
  The state folder `https://www2.census.gov/geo/pvs/luca/<state FIPS>/` lists one file per participating
  government. For a county government the name is `Census_Address_Block_Counts_2<state FIPS><county FIPS>00000.txt`
  (Martin: `2` + `21159` + `00000`; McDowell, WV: `25404700000`). **(The naming rule is inferred from these
  files, not documented.)** `python -m rural_luca plan <county> --check-remote` checks that the file exists.
  A county whose government did not take part in LUCA may have no file; set `census.luca_url` by hand then.
- **Vintage:** file dated 2026-08-05 in the directory listing.
- **Licence:** US government work, public domain. Credit US Census Bureau.
- A copy is in `data/martin_ky/`.

## 6. Census 2020 TIGER/Line blocks

- **Location:** `https://www2.census.gov/geo/tiger/TIGER2020/TABBLOCK20/tl_2020_21_tabblock20.zip` (cached in
  `cache/tiger/`), filtered to the county (`COUNTYFP20`). These carry `HOUSING20` and `POP20` (2020 Census counts).
- **Vintage:** 2020 Census blocks.
- **Licence:** public domain. Credit US Census Bureau.

## 7. NAIP

- **Publisher:** USDA Farm Service Agency, National Agriculture Imagery Program.
- **Location:** Microsoft Planetary Computer STAC API `https://planetarycomputer.microsoft.com/api/stac/v1`,
  collection `naip`, query `naip:year = 2024`, `naip:state = ky`, searched over the download box padded by
  0.05 degrees (Martin used
  -82.75, 37.60, -82.20, 38.02, and -82.70, 37.65, -82.28, 37.98 for the pilot's sample sheets). Asset `image` (RGBN COG), hrefs signed with
  the `planetary-computer` package. No key needed.
- **Vintage:** 2024 (summer, 60 cm).
- **Licence:** public domain. Credit USDA NAIP.

## 8. KyFromAbove Phase 3 orthoimagery (Kentucky only)

- **Publisher:** Commonwealth of Kentucky, KyFromAbove program. AWS open data: `https://registry.opendata.aws/kyfromabove/`.
- **Location:**
  - Tile index: `https://s3.us-west-2.amazonaws.com/kyfromabove/imagery/orthos/Phase3/TileGrid/kyfromabove_phase3_aerial_5k_grid.gpkg`.
    Its geometries are web mercator; the pipeline overrides the declared CRS with EPSG:3857. Each row has an
    `aws_url`. Cached in `cache/kyfromabove/`; the county's tiles are saved in `data/meta/ortho_index.gpkg`.
  - Tiles: `https://kyfromabove.s3.us-west-2.amazonaws.com/imagery/orthos/Phase3/KY_KYAPED_2023_Season1_3IN/<tile>_2023_Season1_3IN_cog.tif`
    (Martin: 312 tiles from 2023 season 1 and 14 from `.../KY_KYAPED_2022_Season2_3IN/...`). Read in place through
    GDAL `/vsicurl/`; the season varies by tile and comes from the index.
- **Vintage:** 3-inch leaf-off, 2022–2024 by area (Martin: spring 2023 and a few 2022 season 2 tiles).
- **Licence:** public domain; credit requested: "KyFromAbove, Commonwealth of Kentucky". The AWS registry lists it
  as "Public Domain with Attribution".

## 9. KyFromAbove Phase 3 point cloud (Kentucky only)

- **Location:**
  - Tiles: `https://kyfromabove.s3.us-west-2.amazonaws.com/elevation/PointCloud/Phase3/N{row:03d}E{col:03d}_LAS_Phase3.copc.laz`,
    5,000 ft tiles in EPSG:3089. `row = 872 - floor(y / 5000)`, `col = floor(x / 5000) - 755` (fitted in the
    pilot against the tile index). Read with PDAL `readers.copc` and a bounds filter.
  - Tile index: `https://s3.us-west-2.amazonaws.com/kyfromabove/elevation/PointCloud/TileGrids/kyfromabove_phase3_pointcloud_5k_grid.gpkg`,
    layer `phase3_pointcloud_tile_index` (used to skip tiles that do not exist; cached in `cache/kyfromabove/`).
- **Vintage:** 2024, about 7 points per m², no building class. **(Collection year from the pilot's notes, not
  checked in code.)**
- **Licence:** as 8.

## 10. KyFromAbove Phase 3 obliques (Kentucky only)

- **Location:**
  - Seasons: the `FlightInformationData_GPKG/` prefix is listed from S3 once (cached). Step `indexes` keeps every
    season whose frame boundary layer covers enough of the county (`obliques.eo_min_cover`). In December 2026 the
    seasons were 2022_Season2, 2023_Season1, 2023_Season2 and 2024_Season1. Martin used 2023_Season1 only.
  - Exterior orientation, per season: `https://kyfromabove.s3.us-west-2.amazonaws.com/imagery/obliques/Phase3/FlightInformationData_GPKG/KY_KYAPED_<season>_3IN_ImageFrameEO.gpkg`,
    read through `/vsicurl/` with a bbox filter (zone bounds padded by 10,000 ft). One row per frame: `ID`, `X, Y, Z`
    (EPSG:3089 ft), `Omega, Phi, Kappa`, flight date and time, camera name and constants (`CamWidthPx`,
    `CamHeighPx`, `CamFocalMm`, `CamCCDResU`, `CamPpxMm`, `CamPpyMm`). 65,440 frames for Martin
    (copy in `data/martin_ky/meta/eo.parquet`).
  - Frames: `https://kyfromabove.s3.us-west-2.amazonaws.com/imagery/obliques/Phase3/<ID>.tif`, for example
    `KY_KYAPED_2023_Season1_3IN/Bwd_2081_35741.tif`. Cameras `Fwd`, `Bwd`, `Left`, `Right` (and nadir `Color`, not used).
  - DEM sidecar per frame: `https://kyfromabove.s3.us-west-2.amazonaws.com/imagery/obliques/Phase3/<ID>.json`
    (`lowerLeftX`, `lowerLeftY`, `cellSize`, `value` grid), used for the ground height under a spot.
  - Frame boundary layers, used to choose the seasons (cached in `cache/kyfromabove/`):
    `.../FlightInformationData_GPKG/KY_KYAPED_<season>_3IN_ImageFrameBoundary.gpkg` (copies in `data/martin_ky/meta/`).
  - Project metadata: `https://s3.us-west-2.amazonaws.com/kyfromabove/imagery/obliques/Phase3/Metadata/KYSW_Obliques_KYAPED_Project_Metadata.xml`.
- **Vintage:** 3-inch, leaf-off. Martin: flights 2023-02-04 to 2023-04-13 (2023 season 1).
- **Licence:** as 8.
- To find other places with public obliques, see `docs/oblique_inventory.md`.

## 11. GeoAI building model

- **Publisher:** opengeos (GeoAI project, `https://github.com/opengeos/geoai`).
- **Location:** `https://huggingface.co/giswqs/geoai/resolve/main/building_footprints_usa.pth` (Hugging Face
  repo `giswqs/geoai`). Loaded into torchvision `maskrcnn_resnet50_fpn(num_classes=2)` with `weights_only=True`.
  Step `detect` downloads it to `models/` once (not committed).
- **Licence:** MIT. Credit "GeoAI by opengeos".

## 12. Site libraries

- Leaflet 1.9.4 from `cdnjs.cloudflare.com` (BSD-2-Clause). Fonts Instrument Sans and Sofia Sans Condensed from
  Google Fonts (SIL Open Font License).

## 13. KyFromAbove Phase 3 DEM (Kentucky only)

- **Location:** `s3://kyfromabove/elevation/DEM/Phase3/` (anonymous, `us-west-2`), for example
  `https://kyfromabove.s3.us-west-2.amazonaws.com/elevation/DEM/Phase3/N103E397_2023_DEM_Phase3_cog.tif`. Cloud-
  optimised GeoTIFFs on the lidar's 5,000 ft grid, EPSG:3089, 2,500 x 2,500 cells, overviews 2–16. File names
  carry a collection year that varies by tile, so the prefix is listed once (8,698 keys in December 2026, cached
  as `cache/kyfromabove/dem_keys.json`); where a tile has several years the last key in sorted order is used.
  Step `buildable` reads windows at overview level `sweep.dem_overview_level`.
- **Licence:** as 8.

## 14. ESA WorldCover 2021

- **Publisher:** European Space Agency, WorldCover project.
- **Location:** `https://esa-worldcover.s3.eu-central-1.amazonaws.com/v200/2021/map/ESA_WorldCover_10m_2021_v200_<tile>_Map.tif`
  (3 x 3 degree COG tiles, 10 m). Only class 10 (tree cover) is used, to screen sweep tiles.
- **Vintage:** 2021, version 200.
- **Licence:** CC BY 4.0. Credit "© ESA WorldCover project 2021 / Contains modified Copernicus Sentinel data
  (2021) processed by ESA WorldCover consortium".

## 15. Census 2020 gazetteer

- **Location:** `https://www2.census.gov/geo/docs/maps-data/data/gazetteer/2020_Gazetteer/2020_Gaz_counties_national.zip`,
  Kentucky rows only, saved as `configs/ky_counties.csv` (FIPS, name, land area, interior point). It gives each
  county's name, UTM zone and the size of the box used by `plan --check-remote`.
- **Licence:** public domain. Credit US Census Bureau.

## 16. LA County eGIS layers (Palmdale pilot)

- **Publisher:** County of Los Angeles, eGIS.
- **Location:** ArcGIS Online feature services under
  `https://services.arcgis.com/RmCCgQtiZLDCtblq/arcgis/rest/services`: `eGIS_Addressing_ADDRESS_POINTSv2` (CAMS
  address points), `Countywide_Building_Outlines_(2020)` (layers 0 and 1), `LA_County_Parcels_(Public)` and
  `EPIC-LA_Case_History_view` (unincorporated building permits). Street-name fields are not requested.
- **Licence:** LA County eGIS Terms of Use. Credit County of Los Angeles.

## 17. LA County 2023 orthophoto (LARIAC7, Palmdale pilot)

- **Publisher:** County of Los Angeles (LARIAC program), served through the county's public aerial basemap web map
  (ArcGIS item `34224d8a27c142cf825c4187185c33fe`, "for use as a basemap for mapping applications").
- **Location:** WMTS tiles at `https://svc.pictometry.com/Image/BCC27E3E-766E-CE0B-7D11-AA4760AC43ED/wmts/PICT-LARIAC7--KCrSFBeqgG/default/GoogleMapsCompatible/{z}/{x}/{y}.png`
  (`LARIAC_URL` overrides it). Tiles load anonymously, with no referrer.
- **Vintage:** 2023, 4-inch.
- **Licence:** LA County eGIS Terms of Use. Credit County of Los Angeles, LARIAC.

## 18. USGS 3DEP lidar, CA_LosAngeles_1_B23 (Palmdale pilot)

- **Publisher:** US Geological Survey.
- **Location:** `https://s3-us-west-2.amazonaws.com/usgs-lidar-public/CA_LosAngeles_1_B23/ept.json`, read in
  windows with PDAL.
- **Vintage:** 2023.
- **Licence:** US public domain. Credit USGS 3DEP.

## 19. California HCD Housing Element Annual Progress Report, Table A2 (Palmdale pilot)

- **Publisher:** California Department of Housing and Community Development.
- **Location:** data.ca.gov CKAN `datastore_search`, resource `fe505d9b-8c36-42ba-ba30-08bc4f34e022`, filtered to
  `JURIS_NAME` PALMDALE and LOS ANGELES COUNTY. Street-address fields are not kept.
- **Licence:** as stated on data.ca.gov for the dataset. Credit California HCD.

## 20. LA County DRP unincorporated planning areas (Palmdale pilot)

- **Publisher:** County of Los Angeles, Department of Regional Planning.
- **Location:** `UNINCORPORATED_Areas_by_DRP_Planning_Area` feature service (same ArcGIS host as 16).
- **Licence:** LA County eGIS Terms of Use.

## 21. TIGER/Line 2020 places, California (Palmdale pilot)

- **Publisher:** US Census Bureau. File `tl_2020_06_place.zip`, saved as `$R/dl/place06.zip`.
- **Licence:** US public domain.

**USDOT NAD in California.** NAD (2) holds no address points in California, so the Palmdale pilot has no NAD
layer; county address points (16) stand in for it.

## Imagery that is not stored in the repo

Chips, review panels, sprite sheets and basemap tiles are derived from sources 7, 8 and 10 and are not committed.
To make them again for Martin from the shipped results:

1. Create the output folders and copy the shipped files into the places the pipeline expects
   (see the table in `data/martin_ky/README.md`), or run the pipeline from the start.
2. Image chips (six 60 m views per spot): `./run.sh 21159 --only chips`. This needs
   `work/cand_*.csv`, `data/meta/ortho_index.gpkg` and `data/eo.parquet`, and reads NAIP, ortho and oblique
   frames over HTTP. About 2,600 spots, about 200 MB of webp.
3. Review panels (chips with overlays) and AI-check batches: `./run.sh 21159 --only review`.
4. Basemap tiles from the ortho: `./run.sh 21159 --only basemap` (85 sheets, about 40 MB of webp,
   read from the COGs' overviews).
5. Sprite sheets and site data: `./run.sh 21159 --only site`.
