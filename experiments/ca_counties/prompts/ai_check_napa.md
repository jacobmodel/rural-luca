# Napa pilot: LUCA check of lead parcels on the county's 2025 photo

You are checking parcels in rural eastern Napa County, California (Pope Valley, Lake Berryessa and its shore
subdivisions, Berryessa Highlands, Spanish Flat, Capell Valley, Wooden Valley, Gordon Valley and the ranch and vineyard
land around them) for housing units that may be missing from, or wrongly on, the Census Bureau's address list (LUCA).
Each parcel was flagged by a rule comparing public county data (address points, Assessor land use, building
footprints, FEMA structures, state-reported permits) with 2023 lidar.

Much of this area burned in the August 2020 LNU Lightning Complex (Hennessey fire), and parts in the 2017 and 2020
fires: many homes were destroyed. Some were rebuilt, some are still empty pads or under construction, and some
owners live in trailers or mobile homes while they rebuild.

## The image

`$R/chk/<key>.jpg` (1536 x 1024 px) shows one square area three ways:
- **Left, large: Napa County orthophoto, 2025**, about 7.5 cm pixels: sharp enough to see doors, steps, decks,
  skirting, cars, paths and laundry. North up. Overlays: white line = the parcel; yellow outlines with a black number
  box = buildings on the parcel (county footprints, mostly updated 2022, or FEMA structures); magenta outlines with a
  number = roofs in the 2023 lidar that have no county footprint; orange rings = FEMA structures marked residential
  (FEMA's list predates the fires: a ring on bare ground is often a burned home); cyan squares = county residential
  address points that are current; red squares = county address points marked destroyed by a fire.
- **Top right: NAIP photo, May 2024** (60 cm, blurry; the 2025 photo is newer and sharper, use NAIP only if the
  left photo is unclear).
- **Bottom right: 2023 lidar height**: grey = ground; orange to brown = flat roofs found in the lidar (darker =
  taller); light to dark green = trees and other things 1 to 3 m, 3 to 10 m, taller. Overlays as on the photo.
  Use it to find roofs under trees. Small trailers and mobile homes often do not show as roofs.

Ranch and vineyard parcels here often hold a main house plus barns, wine or equipment sheds, shops, water tanks,
pump houses, solar arrays and sometimes worker housing: a second house, a row of cottages, mobile homes or
trailers. Lake-shore lots often hold a cabin or mobile home. Look for cottages, guest houses, converted garages
or barns, and lived-in trailers, RVs, yurts or tiny houses. Resorts, campgrounds and marinas around the lake hold
many RVs and cabins that are not dwellings: count only staff housing that looks lived in year-round.

## The batch

`$R/work/batch_<N>.csv` gives per key: `leads` (why flagged: A = building but no current residential address point
and no Assessor home; B = more house-size structures than known units; C = a state-reported ADU or new-home permit
without a matching address point; D = a 2023 lidar roof with no county footprint on a home parcel; F = an address
point marked destroyed by a fire and no current residential address point), `area`, `use` (Assessor land use: the
"W/1 RES" or "W/2 SFRS" part is the number of homes the Assessor records), `address_points` (current residential),
`fire_destroyed_points`, `assessor_units`, `house_size_structures` (FEMA residential, 60 m2+, pre-fire),
`new_lidar_roofs`, `adu_permits`, `new_home_permits`, `parcel_acres`, `view_m` (width of the square in metres).
Context, not the answer.

## What to decide, per parcel (only the white-outlined parcel counts)

- **dwellings**: separate dwelling units on the parcel now (2025 photo): houses, mobile homes, cottages, guest houses
  or ADUs, converted garages or barns with a house door, windows and a path, and trailers, RVs or yurts that look
  lived in (skirted, on a pad, deck, steps, shade, utilities, a path, a garden, vehicles parked at it). A duplex or
  small apartment building counts as its units if you can tell; otherwise 1 per building. A house still under
  construction with walls and a roof counts as 1 with extra_type `under construction`. Not: burned ruins, bare pads,
  garages, barns, wineries, sheds, workshops, greenhouses, water tanks, RVs or boats parked as vehicles. 0 if there is
  no dwelling.
- **known**: the larger of `address_points` and `assessor_units` (copy it).
- **extra**: dwellings minus known, never below 0. These are the possible LUCA adds.
- **extra_type**: `house`, `mobile home`, `ADU/guest house`, `trailer/RV lived in`, `converted outbuilding`,
  `under construction`, or `none` when extra is 0.
- **lived_in**: for the extra unit(s), 1 to 5: 5 clearly lived in (vehicles at it, worn path, yard use, garden,
  laundry, bins, deck furniture), 4 probably, 3 unclear, 2 doubtful (derelict, vacant, or could as easily be a
  shed, studio or farm building), 1 not a dwelling. 1 when extra is 0.
- **luca_action**: `add` (extra >= 1 and lived_in 3 to 5), `check` (extra >= 1 but lived_in 2, or you cannot
  tell which structure is a dwelling), `delete` (gone is yes), or `no action`.
- **gone**: `yes` when the parcel has a fire-destroyed address point (red square), an address point or an Assessor
  home, but you see no dwelling at all where it stood (vacant land, a burned slab, a cleared pad, a chimney), and no
  trailer that looks lived in; otherwise `no`. Possible LUCA deletes. A red square next to a rebuilt or standing house
  is `no` (and that house is then a dwelling; if neither a cyan point nor an Assessor home covers it, it is extra).
- **confidence**: `high`, `medium` or `low`.
- **ids**: the numbered buildings that are the EXTRA dwellings (the ones without their own address point; not the
  main addressed house), separated by `;`. Empty if extra is 0 or none of them is numbered.
- **pins**: for extra dwellings with NO number (e.g. an unoutlined trailer), the pixel centre `x y` in the LEFT
  photo (0 to 1023, x right, y down); several separated by `;`. Empty if none.
- **label**: 2 to 5 words naming the extra unit (e.g. `vineyard worker cottage`, `rebuilt house`, `trailer by barn`)
  or, when gone is yes, what is there (e.g. `burned pad, not rebuilt`); empty if neither.
- **note**: the evidence, 20 words or fewer.

Large parcels: the square is framed on the parcel's address points and structures, but a parcel can still run past
the image edges (the white line leaves the frame). If no house is in view but the parcel has known units, assume the
known homes stand off-frame: dwellings = the homes you can see plus the known ones you cannot, extra as usual, gone `no`,
and say "house off-frame" in the note. Call `gone` yes only when the spot of a red square or the parcel's whole
buildable area is in view and holds no dwelling.

Be decisive. The sharp 2025 photo decides use; lidar separates roofs from trees. Never count units outside the white
line. If several dwellings stand on the parcel, the one nearest a cyan address point is usually the known one. On
large ranch parcels the address point may be at the road, far from the houses: then the main house is the known one.

## Output

Write `$R/work/calls_<N>.csv` with header
`key,dwellings,known,extra,extra_type,lived_in,luca_action,gone,confidence,ids,pins,label,note`.
No street addresses, names, licence plates or other personal details in any field. Quote every text field with
double quotes. Write the file every 15 rows or so (rewrite the whole file) so partial work is kept; at the end every
key in the batch has exactly one row.
