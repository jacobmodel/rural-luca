# Pinpoint the possible missing dwelling

Each image is a 2023 county aerial photo (about 10-30 cm a pixel), 1024 x 1024 px, north up.
- White line: the parcel being reviewed.
- Yellow outlines with a black number box: buildings on that parcel (from county outlines, lidar or FEMA). The number is the building id.
- Cyan squares: county address points.

An earlier check, made on blurrier 60 cm photos, said the parcel holds more dwellings than the county records show. Its call is given per row: `extra` (how many extra dwellings), `type` and `note`.
Your job: find WHICH structure is the extra dwelling, using the sharper photo.

A dwelling is a place someone could live: house, mobile or manufactured home, ADU or guest house, converted garage with windows/door/AC, a trailer or RV set up long term (skirting, deck, shade structure, utility hookups, worn path). Not: detached garages, barns, sheds, carports, shade structures, pools, parked vehicles, junk.
A dwelling with an address point on or right next to it is already known: do not pick it. Pick the extra ones (usually the second home, rear unit, or mobile home).

For each key, Read the image `pd/pin/<key>.jpg` (path relative to the run directory), then write one CSV row:

`key,seen,ids,pins,label,confidence,why`
- seen: `yes` (you can see the extra dwelling(s)), `no` (the sharper photo shows no extra dwelling), `unsure`
- ids: numbered buildings that are extra dwellings, separated by `;` (empty if none)
- pins: for extra dwellings with NO number (e.g. an unoutlined trailer or mobile home), pixel centre `x y`, several separated by `;` (empty if none). x right, y down, 0-1023.
- label: 2-5 words naming it, e.g. `rear mobile home`, `converted garage ADU`, `RV with deck`
- confidence: high, medium or low
- why: at most 15 words, what in the photo shows it is (or isn't) lived in

Rules: no street addresses, names, plates or personal details. Quote the label and why fields with double quotes. Write the header once, then one row per key, to the output file named in your task, using the Write tool once at the end (or append in chunks of about 20 rows). Do not skip keys.
