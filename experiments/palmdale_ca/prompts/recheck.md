# Palmdale pilot: LUCA re-check on the county's 4-inch photo

You are checking parcels in and around Palmdale, Los Angeles County, California, for housing units that may be
missing from the Census Bureau's address list (LUCA). Each parcel was flagged by a rule comparing public county
data (address points, Assessor units, building outlines, FEMA structures, permits) with 2023 lidar.

## The image

`$R/chk/<key>.jpg` (1536 x 1024 px) shows one square area three ways:
- **Left, large: LA County 2023 aerial photo**, about 10 to 30 cm a pixel (sharp: you can see doors, steps,
  skirting, AC units, decks, cars, paths). North up. Overlays: white line = the parcel; yellow outlines with a
  black number box = buildings on the parcel (county 2020 outlines, or FEMA structures); magenta outlines with a
  number = roofs found in 2023 lidar that are not in the 2020 outlines; orange rings = FEMA structures marked
  residential; cyan squares = county address points.
- **Top right: NAIP photo, May 2024** (60 cm, blurry, but newer: use it for anything built or removed since 2023).
- **Bottom right: 2023 lidar height** (grey ground, blue 1 to 3 m, brown 4 to 6 m, red tall, mostly trees; it has
  its own parcel/outline overlays). Mobile homes are long narrow boxes 3 to 4 m tall.

Desert lots here often hold a main house plus mobile homes, trailers, sheds, garages, carports, containers and
animal pens. A long white or light box about 4 x 15 to 4 x 20 m is usually a mobile home or trailer.

## The batch

`$R/work/batch2_<N>.csv` gives per key: `leads` (A = building but no
address point and no Assessor unit; B = more house-size structures than known units; C = a permitted ADU or new
home without a matching address point; D = a new 2023 lidar roof), `area`, `use` (Assessor use),
`address_points`, `assessor_units`, `house_size_structures`, `new_lidar_roofs`, `adu_permits`,
`new_home_permits`, `parcel_acres`, `view_m` (width of the square in metres). Context, not the answer.

## What to decide, per parcel (only the white-outlined parcel counts)

- **dwellings**: separate dwelling units on the parcel now: houses, mobile homes, guest houses or ADUs, converted
  garages with a door/windows/AC, and trailers or RVs that look lived in (skirted, on a pad, deck, steps, shade
  structure, AC or utilities, a path, vehicles parked at it). A duplex or small apartment building counts as its
  units if you can tell; otherwise 1 per building. Not: garages, barns, sheds, carports, containers, greenhouses,
  RVs parked as vehicles. 0 if there is no dwelling.
- **known**: the larger of `address_points` and `assessor_units` (copy it).
- **extra**: dwellings minus known, never below 0. These are the possible LUCA adds.
- **extra_type**: `house`, `mobile home`, `ADU/guest house`, `trailer/RV lived in`, `converted outbuilding`,
  `under construction`, or `none` when extra is 0.
- **lived_in**: for the extra unit(s), 1 to 5: 5 clearly lived in (vehicles at it, worn path, yard use, shade,
  pool, laundry, bins, garden, AC), 4 probably, 3 unclear, 2 doubtful (derelict, vacant, or could be a shed),
  1 not a dwelling. 1 when extra is 0.
- **luca_action**: `add` (extra >= 1 and lived_in 3 to 5), `check` (extra >= 1 but lived_in 2, or you cannot
  tell which structure is a dwelling), or `no action`.
- **gone**: `yes` only if the parcel has an address point or Assessor unit but you see no dwelling at all
  (vacant lot, ruins, slab) AND it is a residential use; otherwise `no`. Possible LUCA deletes.
- **confidence**: `high`, `medium` or `low`.
- **ids**: the numbered buildings that are the EXTRA dwellings (the ones without their own address point; not the
  main addressed house), separated by `;`. Empty if extra is 0 or none of them is numbered.
- **pins**: for extra dwellings with NO number (e.g. an unoutlined trailer), the pixel centre `x y` in the LEFT
  photo (0 to 1023, x right, y down); several separated by `;`. Empty if none.
- **label**: 2 to 5 words naming the extra unit, e.g. `rear mobile home`, `converted garage ADU`; empty if none.
- **note**: the evidence, 20 words or fewer.

Be decisive. The sharp photo decides use; lidar separates roofs from trees; NAIP 2024 shows recent changes.
Never count units outside the white line. If several dwellings stand on the parcel, the one nearest an address
point is usually the known one.

## Output

Write `$R/work/calls2_<N>.csv` with header
`key,dwellings,known,extra,extra_type,lived_in,luca_action,gone,confidence,ids,pins,label,note`.
No street addresses, names, licence plates or other personal details in any field. Quote every text field with
double quotes. Write the file every 15 rows or so (rewrite the whole file, or append) so partial work is kept;
at the end every key in the batch has exactly one row.
