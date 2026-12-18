# Palmdale pilot: LUCA check of lead parcels

You are checking parcels in and around Palmdale, Los Angeles County, California, for housing units that may be
missing from the Census Bureau's address list (LUCA). Each parcel was flagged by a rule comparing public county
data (address points, Assessor units, building outlines, FEMA structures, permits) with 2023 lidar.

## The views

`$R/work/views/<key>.webp` is one image with three panels of the same square area
(the parcel, with some margin; the batch gives the width in metres):
1. **NAIP aerial photo, May 2024** (60 cm pixels, sharpened; small things are blurry).
2. **The same photo with overlays**: white line = the parcel; yellow outlines = county building outlines (2020);
   magenta outlines = roofs found in 2023 lidar that are not in the 2020 outlines (new or missed buildings);
   orange rings = FEMA structures marked residential; cyan squares = county address points.
3. **2023 lidar height**: shaded relief, coloured by height above ground (grey = ground, blue = low, about 1 to 3 m,
   brown = 4 to 6 m, red = tall, mostly trees). Roofs show as flat-shaded shapes with straight edges; mobile homes
   are long narrow boxes about 3 to 4 m tall.

Desert lots here often hold a main house plus mobile homes, trailers, sheds, garages, carports, containers and
animal pens. A long white or light box about 4 x 15 to 4 x 20 m is usually a mobile home or trailer.

## The batch

`$R/work/batch_<N>.csv` gives per key: `leads` (why flagged:
A = building but no address point and no Assessor unit; B = more house-size structures than known units;
C = a permitted ADU or new home without a matching address point; D = a new 2023 lidar roof), `area`
(Palmdale city or unincorporated), `use` (Assessor use), `address_points`, `assessor_units`,
`house_size_structures` (FEMA residential, 60 m2+), `new_lidar_roofs`, `adu_permits`, `new_home_permits`,
`parcel_acres`, `view_m` (width of each panel in metres). Use them as context, not as the answer.

## What to decide, per parcel (only the white-outlined parcel counts)

- **dwellings**: how many separate dwelling units you can see on the parcel now: houses, mobile homes,
  guest houses or ADUs (a small separate house), and trailers or RVs that look lived in (skirted, on a pad,
  with a deck, steps, shade structure, AC or utilities, a path, vehicles parked at it). A duplex or small
  apartment building counts as its units if you can tell; otherwise 1 per building. Do not count garages,
  barns, sheds, carports, containers, greenhouses, or RVs parked as vehicles. Use 0 if there is no dwelling.
- **known**: the larger of `address_points` and `assessor_units` (copy it).
- **extra**: dwellings minus known, never below 0. These are the possible LUCA adds.
- **extra_type**: what the extra unit(s) are, the most likely one: `house`, `mobile home`, `ADU/guest house`,
  `trailer/RV lived in`, `converted outbuilding`, `under construction`, or `none` when extra is 0.
- **lived_in**: for the extra unit(s), 1 to 5: 5 clearly lived in (vehicles at it, worn path, yard use, shade,
  pool, laundry, trash bins, garden), 4 probably, 3 unclear, 2 doubtful (derelict, vacant, or could as easily be
  a shed), 1 not a dwelling. Use 1 when extra is 0.
- **luca_action**: `add` (extra >= 1 and lived_in 3 to 5), `check` (extra >= 1 but lived_in 2, or you cannot
  tell which structure is a dwelling), or `no action`.
- **gone**: `yes` if the parcel has an address point or Assessor unit but you see no dwelling at all (vacant lot,
  only ruins or a slab); otherwise `no`. These are possible LUCA deletes.
- **confidence**: `high`, `medium` or `low`.
- **note**: the evidence, 20 words or fewer.

Be decisive and look at all three panels: the lidar panel separates roofs from trees and shows small buildings the
blurry photo hides; the photo shows use (vehicles, paths, yards). Never count units outside the white line.

## Output

Write `$R/work/calls_<N>.csv` with header
`key,dwellings,known,extra,extra_type,lived_in,luca_action,gone,confidence,note`.
No street addresses, names, licence plates or other personal details in any field. Quote fields containing commas.
Write the file every 20 rows or so so partial work is kept; at the end every key in the batch has exactly one row.
