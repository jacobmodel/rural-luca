# Martin County, Kentucky: pilot results

Results of the pilot run (December 2026), the first county run end to end. The method is in the
[README](../README.md); every input is public (see [`SOURCES.md`](../SOURCES.md)).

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
- **Downloads.** Step `exports` writes `candidates.csv` (3,223 queue rows, 2,646 spots: suggested action,
  `spot_id` and `primary`, block GEOID as text, coordinates, AI call and note, and source IDs: FEMA `BUILD_ID` with
  occupancy and image date, Overture building and address IDs, NAD UUID, a lidar roof ID; for possible adds, the
review rank, occupancy score, type, cues and concern), `blocks.csv` (348
  blocks with any count; its columns sum to the table above) and `<name>_luca_review.zip`, a GeoPackage in
  EPSG:4326 with candidates, their outlines, blocks and county totals. No street addresses are written. The page
  has a Results tab (headline figures, where the leads came from, the map with tag filters, a strip of unit
  cards to step through with the arrow keys, one large aerial view with five smaller ones that opens full-screen
  with zoom, definitions and a brief method) and a Methods tab (short findings, removes, steps to a LUCA
  submission). A "go to an ID or block" box and a clickable block layer sit beside the map.

The result files are in `data/martin_ky/`, described in `data/martin_ky/README.md`. To rebuild the site from
them, see the README ("Martin County").
