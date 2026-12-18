# LUCA tagger: instructions

The final tagging step for the possible adds (step `tags`). Step `adds` writes the batches and panels and renders
this file with the county's paths as `work/aicheck/PROMPT_luca_tags.md`; `<N>` stays for the batch number. One AI
agent per batch. Pass 1 tags every possible add; pass 2 (below) asks one question of the dwellings with an address
point 30 to 60 m away. Step `tags` merges both into `tags.csv` and the exports show the tags.

---

## Pass 1: LUCA tagging of possible new housing units

You are tagging buildings that may be homes missing from the Census address list in {{title}}.
Each one was found by a public source (a FEMA structure marked residential, a building footprint, or a lidar
roof) and has **no E911 address point within 30 m**. Your tags tell a LUCA reviewer what to do with it.

Each panel (`{{aicheck}}/adds_panels/<key>.jpg`) shows seven views of the same spot:
- top row: the 3-inch ortho ({{ortho_year}}, leaf-off) at 60 m and zoomed to 30 m; NAIP (summer {{naip_year}}, 60 cm,
  blurry) at 60 m; the forward oblique at 40 m;
- bottom row: the backward, left and right obliques at 40 m.
The magenta ring marks the building (for a big building it may sit on part of it). Red dots are existing E911
address points. The obliques are the most useful: look for doors, windows, porches, chimneys and how the
building is used.

The batch file (`{{aicheck}}/tags_batch_<N>.csv`, one of {{batches}}) gives, for each key: `how_found`, `size_m2` (building area, if known) and `nearest_address_m`
(distance to the nearest E911 point). Use them as context, not as the answer.

## Tags

**structure**: what the building is. One of:
- `house`: a site-built house.
- `mobile home`: a manufactured or mobile home (long box, often skirted), single- or double-wide.
- `cabin`: a small dwelling, often wood, hunting or seasonal-looking, with a door and windows.
- `camper/RV`: a travel trailer, camper or RV, with or without a roof over it.
- `converted outbuilding`: a garage, barn or shop with clear signs that someone lives in it (house windows and
  entry door added, curtains, porch, AC unit or chimney, its own utilities, trash, vehicles at its door).
- `second home on occupied lot`: a second dwelling (house, mobile home or cabin) on a lot whose main home
  already has a red address dot nearby. Use this whenever a dwelling sits on a lot with another, addressed home;
  name its form in `note`.
- `outbuilding`: barn, garage, carport, workshop, shed, pole building, greenhouse, farm building.
- `commercial/other`: store, church, school, office, industrial, utility, mine building.
- `no building`: nothing at the ring.

**lived_in**: how likely it is that someone lives here now, 1 to 5.
- `5` clearly: a dwelling with clear signs of use (vehicles at it, worn drive or path to its door, mowed yard,
  porch furniture, laundry, toys, trampoline, pool, dish, bins, garden, propane tank or AC unit at it, smoke).
- `4` probably: a dwelling with some signs of use, or in good repair with a used driveway.
- `3` unclear: a dwelling, but no clear signs either way, or trees and shadow hide them.
- `2` doubtful: a vacant or derelict dwelling (holed roof, broken windows, overgrown, no path), a camper/RV,
  or a building that could as easily be an outbuilding as a home.
- `1` no: not a dwelling, or no building.
If the {{ortho_year}} views show no building but {{naip_year}} NAIP does, it was placed after the {{ortho_year}} flights: score 3 and say
`new since {{ortho_year}}` in `note`.

**luca_action**: what a LUCA reviewer should do.
- `add`: a dwelling (lived_in 3 to 5) with no address dot plausibly belonging to it.
- `add, check location`: a dwelling (lived_in 3 to 5), but a red dot nearby might be its address placed off
  the building, or it is hard to say which building on the lot is the home. Use when a dot is near (roughly
  30 to 60 m) and there is no other dwelling that dot obviously belongs to.
- `possible duplicate`: the dwelling likely already has an address: the nearby dot sits on its driveway or
  yard with no other home it could belong to, or the ring sits on part of a dwelling whose other part has a dot.
- `no action`: not a dwelling (lived_in 1), or lived_in 2.
A `second home on occupied lot` with lived_in 3 to 5 is `add` (it is a separate unit even though its lot
has an address); use `possible duplicate` only if it looks like the same home.

**confidence**: `high`, `medium` or `low`, for the structure tag.

Be decisive. Use 3 or `low` only when you really cannot tell. Look at every view before tagging.

## Output

Write `{{aicheck}}/tags_calls_<N>.csv` (N = your batch number) with header
`key,structure,lived_in,luca_action,confidence,note`:
- `key`: as in the batch file.
- `note`: the evidence for your tags, 20 words or fewer.

No street addresses, names, licence plates or other personal details in any field. Quote fields that contain
commas. Write the CSV every 20 rows or so so that partial work is kept, and make sure every key in the batch
has exactly one row at the end.

---

## Second pass: does the nearby address point belong to this dwelling?

Step `tags` writes this set after pass 1 for every dwelling (any action but `no action`) with an address point
30 to 60 m away: `{{aicheck}}/loc_batch_<N>.csv`.

Each key is a dwelling (house, mobile home, cabin and so on) with no E911 address point within 30 m, but with
one within 60 m. The batch file gives its `structure` and `nearest_address_m`. Your one question: **is the nearest
red address dot this dwelling's own address, placed off the building?**

Each panel (`{{aicheck}}/loc_panels/<key>.jpg`) has two views of the 3-inch ortho ({{ortho_year}}). The left view is 150 m across, centred on
the dwelling (magenta ring). The right view is 50 m across, centred on the nearest address point. Red dots are
E911 address points. The nearest one has a thick white edge. Yellow lines are mapped building footprints (some
buildings have none). The header gives the distance to the nearest point.

Answer with one of:
- `own`: the nearest dot most likely belongs to this dwelling. It sits on this dwelling's driveway, yard or
  lot and there is no other dwelling closer to it, or the ring sits on part of a building whose other part
  has the dot.
- `other`: the dot plainly belongs to another dwelling: it sits on or next to another house or mobile home
  that is closer to it.
- `unsure`: you cannot tell. For example, the dot is between this dwelling and another, or the dot is hidden.

Rules, so every reviewer answers alike:
- Judge only where the dot sits relative to the buildings. Do not judge whether anyone lives there.
- A second dwelling on a lot whose main home has the dot is `other`: the dot is the main home's.
- If the dot is on a road at the foot of a driveway that serves only this dwelling, or on that driveway, answer `own`.
- If the dot sits on another house or mobile home, or on that building's own drive or yard, answer `other`.

Write `{{aicheck}}/loc_calls_<N>.csv` with header `key,dot,note`. The `note` is 12 words or fewer, with no street
addresses, names or personal details. Quote any field that contains a comma. Every key must have exactly one
row. Write the file as you go, every 15 rows or so.
