# McDowell County, West Virginia: earlier experiments

These scripts are kept for the record. They ran before the Martin County pipeline, against a public field survey
of housing units in five McDowell County census tracts (a study of address-list gaps run in 2025–26, whose
survey layers were public on ArcGIS Online). Most of them did not work. They are copied as they were, except
that session-specific proxy and certificate settings were removed. Paths are relative to the old working folder
and will not run unchanged. No data is included: the survey layers were not ours to redistribute, and the
WV GIS leaf-off mosaic used in some image chips may not be redistributed.

| Script | What it tried | Outcome |
|---|---|---|
| `get_shape.py`, `labels.py` | Download the public field-survey layers and turn them into labelled points (occupied, vacant, new unit, background) | Ground truth for everything below |
| `common.py` | Shared grid and CRS (UTM 17N) helpers | |
| `landsat.py`, `thermal.py`, `stats.py`, `layers.py` | Landsat 8/9 winter thermal, with a terrain model subtracted, scored against the survey | Did not work: AUC 0.54 for occupied vs vacant |
| `eco.py`, `eco_eval.py`, `eco_layers.py` | ECOSTRESS night and day land-surface temperature, 37 usable winter passes | Did not work: AUC 0.52 at night |
| `s2.py`, `snow_eval.py` | Sentinel-2 snow on roofs (heated roofs melt first) | Did not work: too little snow, and 10 m pixels |
| `s1.py`, `s1_eval.py`, `s1_layer.py`, `s1_stats.py` | Sentinel-1 radar brightness and change since 2019 | Did not work: AUC 0.53 occupied vs vacant, 0.50 for change |
| `overture.py`, `overture2.py`, `overture_rail.py` | Overture buildings and rail/road segments for McDowell | Inputs |
| `evaluate.py`, `orphans.py`, `fp_only.py` | Building footprints vs surveyed homes; footprints with no address point as a search list | Worked best: 84% of new units within 30 m of a footprint; about 1 in 10 candidates was a new unit |
| `fema.py`, `fema_eval.py` | FEMA USA Structures vs the survey | Residential-only list had the best hit rate (14%) |
| `tile_plan.py`, `lidar_bldg.py`, `lidar_worker.py`, `lidar_run.py`, `lidar_all.sh`, `lidar_time.py`, `lidar_check.py`, `ept_test.py`, `lidar_eval.py`, `lidar_final.py` | Roofs from USGS 3DEP lidar (2018–19, `WV_FEMAR3_Southcentral_B4_2018`) read with PDAL `readers.ept` from the public `usgs-lidar-public` bucket | Found roofs as well as footprints but added few missed homes. Its roof rule is the one the Martin pipeline uses. `lidar_bldg.py` is the starting point for a 3DEP version of `pipeline/s08_lidar.py` |
| `chip_targets.py`, `chips.py`, `chips25.py`, `chips_lidar.py`, `chips_more.py` | Image chips for review: WV GIS NAIP 2024, NAIP Dec 2018 leaf-off and Virginia NAIP 2025 (Planetary Computer) | Review aid |
| `naip_tiles.py`, `naip25_tiles.py`, `naip_alpha.py`, `repack.py`, `sprites.py`, `sprites2.py` | Basemap tiles and chip sprite sheets for the McDowell web page | Site plumbing |
| `shot*.js` | Playwright screenshots of the McDowell page | Testing |
| `luca_cmp.py` | The original LUCA comparison for both counties. The McDowell half compares LUCA with the field survey; the Martin half is now `pipeline/s07_luca_cmp.py` | |

AUC: 0.5 is chance, 1.0 is perfect.
