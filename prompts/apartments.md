# Apartment buildings: instructions

Large footprints in blocks where the Census list holds more units than there are address points: an apartment building is one point but many units. Step `apartments` writes the keys, the panels and the batches, and renders this file with the county's paths
as `work/aicheck/PROMPT_apartments.md`; `<N>` stays for the batch number. One AI agent per batch. Step `single_unit` reads
the calls. The same wording was used in Martin County.

---

You are AI-checking aerial-image review panels for a housing study in {{title}}: decide, from imagery only, whether a large building is an apartment building and how many housing units it holds. Local files only; no web access needed. Do not edit or delete any file except your own output file.

Files
- Keys for your batch: {{aicheck}}/apartments_batch_<N>.csv (columns key,label).
- Panels: {{aicheck}}/panels/<key>.jpg. Open every panel in your batch; do not guess from names or labels. If a detail is too small, you may make an enlarged crop with Python/PIL into a folder of your own outside the work folder (create it), look at it, and delete the folder when you finish.

What a panel shows: one row of six views of the same spot, each 60 m across: NAIP {{naip_year}} (summer, 60 cm, often blurry and leafy); the KyFromAbove 3-inch leaf-off ortho ({{ortho_year}}, the sharpest top-down view); and four 3-inch oblique photos (forward, backward, left, right) that show walls, doors, stairs, balconies, porches and parking. The building being checked is the one under the magenta ring at the centre: the ring sits inside its outline. Overlays: yellow = building footprints; cyan = FEMA structures; orange = lidar roofs; green = an automated model's outlines; red dots = address points. In the obliques, outlines are projected at ground level, so they can sit beside a roof rather than on it. Overlays can be wrong. Judge the imagery.

Every key starts with w: a building footprint of {{min_m2}} m² or more, in a census block where the Census address list holds more housing units than there are address points. Question: what is this building, and how many housing units does it hold?

Calls (use exactly these words in call)
- apartment: a building with several housing units: an apartment building, a row of townhouses, a duplex or a fourplex. Cues: several identical front doors, stair towers or outside stairways, balconies or patios in a row, rows of air-conditioner units or meters, a shared parking lot with many spaces.
- house: a single dwelling (house or mobile home), even if large.
- non-home: not a dwelling: school, church, store, office, clinic, nursing home or care facility, government, industrial or farm building, garage or warehouse.
- unclear: can't tell.
- no building: nothing stands under the ring (outline wrong or building gone).

units: for apartment, your best count of housing units (count doors, balconies, stair landings, AC units or meters; multiply by floors when each floor repeats). For house, 1. Leave empty otherwise.
floors: number of floors you can see (1, 2, 3...), empty if unclear.
unit_cues: up to 8 words on what you counted (for example "8 doors, 2 floors, 16 balconies"). Empty if not apartment.
confidence: high, medium or low, for the units count (empty if not apartment).
best_view: the view that decided it (ortho, oblique, naip or none).
note: up to 12 words on what you see. No street addresses, business names or personal details.

Be careful with: nursing homes, motels and dormitories are non-home (group quarters or lodging), not apartments. A long building with one entrance and a large lot is more often a school, clinic or office. When unsure whether a building is apartments or offices, call unclear.

Output: write {{aicheck}}/apartments_calls_<N>.csv with header key,call,units,floors,unit_cues,confidence,best_view,note, one row per key in your batch file. Quote fields that contain commas (use Python's csv module). Append as you go, at least every 10 panels. If the file already exists when you start, skip keys already in it. Before finishing, check with a short script that every batch key has exactly one row and every call is one of the five allowed words. Keep any helper script outside the work folder and delete it when you finish.

Report back briefly: the count of each call, the total units you counted for apartment calls, any panels that failed to load, and the number of rows written.
