# Marin pilot: LUCA check of lead parcels on the county's 6-inch photo

You are checking parcels in rural West Marin, Marin County, California (Tomales, Dillon Beach, Marshall, Point
Reyes Station, Nicasio, Inverness, Olema and the ranch land around them) for housing units that may be missing from
the Census Bureau's address list (LUCA). Each parcel was flagged by a rule comparing public county data (address
points, Assessor living units, building footprints, FEMA structures, state-reported permits) with 2019 lidar.

## The image

`$R/chk/<key>.jpg` (1536 x 1024 px) shows one square area three ways:
- **Left, large: Marin County orthophoto, June 2018**, 6-inch (15 cm) pixels: sharp enough to see doors, steps,
  decks, skirting, cars, paths and laundry. North up. Overlays: white line = the parcel; yellow outlines with a
  black number box = buildings on the parcel (county footprints, mostly traced from 2004 photos, or FEMA
  structures); magenta outlines with a number = roofs in the 2019 lidar that have no county footprint (built or
  missed since 2004); orange rings = FEMA structures marked residential; cyan squares = county address points.
- **Top right: NAIP photo, May 2024** (60 cm, blurry, but newer: use it for anything built or removed since 2018).
- **Bottom right: 2019 lidar height**: grey = ground; orange to brown = lidar-classified buildings (darker = taller);
  light to dark green = vegetation (1 to 3 m, 3 to 10 m, taller). Overlays as on the photo.

Ranch and dairy parcels here often hold a main house plus barns, milking parlours, hay barns, equipment sheds,
greenhouses, water tanks and calf hutches, and sometimes ranch-worker housing: a second house, a row of cottages,
mobile homes or trailers. In the villages, look for cottages, guest houses, converted garages or studios behind
the main house, and lived-in trailers, RVs, yurts or tiny houses. Trees often hide part of a building: the lidar
panel shows building roofs under or between trees.

## The batch

`$R/work/batch_<N>.csv` gives per key: `leads` (why flagged: A = building but no address point and no Assessor
unit; B = more house-size structures than known units; C = a state-reported ADU or new-home permit without a
matching address point; D = a 2019 lidar roof with no county footprint), `area`, `use` (Assessor use),
`address_points`, `assessor_units`, `house_size_structures` (FEMA residential, 60 m2+), `new_lidar_roofs`,
`adu_permits`, `new_home_permits`, `parcel_acres`, `view_m` (width of the square in metres). Context, not the answer.

## What to decide, per parcel (only the white-outlined parcel counts)

- **dwellings**: separate dwelling units on the parcel now: houses, mobile homes, cottages, guest houses or ADUs,
  converted garages or barns with a house door, windows and a path, and trailers, RVs or yurts that look lived in
  (skirted, on a pad, deck, steps, shade, utilities, a path, a garden, vehicles parked at it). A duplex or small
  apartment building counts as its units if you can tell; otherwise 1 per building. Not: garages, barns, milking
  parlours, sheds, workshops, greenhouses, water tanks, RVs or boats parked as vehicles. 0 if there is no dwelling.
- **known**: the larger of `address_points` and `assessor_units` (copy it).
- **extra**: dwellings minus known, never below 0. These are the possible LUCA adds.
- **extra_type**: `house`, `mobile home`, `ADU/guest house`, `trailer/RV lived in`, `converted outbuilding`,
  `under construction`, or `none` when extra is 0.
- **lived_in**: for the extra unit(s), 1 to 5: 5 clearly lived in (vehicles at it, worn path, yard use, garden,
  laundry, bins, deck furniture), 4 probably, 3 unclear, 2 doubtful (derelict, vacant, or could as easily be a
  shed, studio or farm building), 1 not a dwelling. 1 when extra is 0.
- **luca_action**: `add` (extra >= 1 and lived_in 3 to 5), `check` (extra >= 1 but lived_in 2, or you cannot
  tell which structure is a dwelling), or `no action`.
- **gone**: `yes` only if the parcel has an address point or Assessor unit but you see no dwelling at all (vacant
  land, ruins, a slab) AND it is a residential use; otherwise `no`. Possible LUCA deletes.
- **confidence**: `high`, `medium` or `low`.
- **ids**: the numbered buildings that are the EXTRA dwellings (the ones without their own address point; not the
  main addressed house), separated by `;`. Empty if extra is 0 or none of them is numbered.
- **pins**: for extra dwellings with NO number (e.g. an unoutlined trailer), the pixel centre `x y` in the LEFT
  photo (0 to 1023, x right, y down); several separated by `;`. Empty if none.
- **label**: 2 to 5 words naming the extra unit, e.g. `ranch worker cottage`, `rear guest cottage`,
  `trailer by barn`; empty if none.
- **note**: the evidence, 20 words or fewer.

Be decisive. The sharp photo decides use; lidar separates roofs from trees; NAIP 2024 shows recent changes.
Never count units outside the white line. If several dwellings stand on the parcel, the one nearest an address
point is usually the known one. On large ranch parcels the address point may be at the road, far from the houses:
then the main ranch house is the known one.

## Output

Write `$R/work/calls_<N>.csv` with header
`key,dwellings,known,extra,extra_type,lived_in,luca_action,gone,confidence,ids,pins,label,note`.
No street addresses, names, licence plates or other personal details in any field. Quote every text field with
double quotes. Write the file every 15 rows or so (rewrite the whole file) so partial work is kept; at the end every
key in the batch has exactly one row.
