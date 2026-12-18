# Unchecked address points (random sample): instructions

A random sample of the address points that are counted as homes without a check (a footprint within 30 m, the nearest FEMA structure residential). Step `unchecked` writes the sample, the panels and the batches, and renders this file with the county's paths
as `work/aicheck/PROMPT_unchecked_sample.md`; `<N>` stays for the batch number. One AI agent per batch. Step `estimate` reads
the calls. The same wording was used in Martin County.

---

You are AI-checking aerial-image review panels for a housing study in {{title}}: decide, from imagery only, what kind of building an address point belongs to. Local files only; no web access needed. Do not edit or delete any file except your own output file.

Files
- Keys for your batch: {{aicheck}}/unchecked_batch_<N>.csv (columns key,label; one of {{batches}} batches).
- Panels: {{aicheck}}/panels/<key>.jpg. Open every panel in your batch; do not guess from names or labels. If a detail is too small, you may make an enlarged crop with Python/PIL into a folder of your own outside the work folder (create it), look at it, and delete the folder when you finish.

What a panel shows: one row of six views of the same spot, each 60 m across: NAIP {{naip_year}} (summer, 60 cm, often blurry and leafy); the KyFromAbove 3-inch leaf-off ortho ({{ortho_year}}, the sharpest top-down view); and four 3-inch oblique photos (forward, backward, left, right) that show walls, doors, porches, signs, steeples, parking lots and vehicles. The spot is the magenta ring at the centre of every view.

Overlays: yellow = existing building footprints; cyan = FEMA structure outlines; orange = lidar roofs; green = an automated building model's outlines; red dots = address points (the one under the magenta ring is the one being checked). In the obliques, outlines are projected at ground level, so they can sit beside or below a roof rather than on it. Overlays can be wrong. Judge the imagery, not the overlays.

Every key starts with u: an address point (the ring) that has a building footprint within 30 m. The points are a random sample of all such points in the county. Question: what is the building this address belongs to? Usually that is the building nearest the ring. Points are often placed at the road or the end of a driveway, so follow the driveway when the ring sits on a road.

Calls (use exactly these words in call)
- home: the address's building is clearly a dwelling, a house or mobile home with residential cues (driveway, cars, porch, steps, skirting, yard, mailbox, laundry, play equipment). A house with a small shop or home business in it, or a store with an apartment visibly attached, is home.
- likely home: probably a dwelling but some doubt (partly hidden, could be a large shed or a small business).
- unclear: can't tell (hidden by trees or shade, or too ambiguous).
- non-home: the address's building isn't a dwelling: church, school, store, office, post office, fire station, government or industrial building, mine facility, farm building, cell tower or utility site, cemetery building, storage building.
- no building: nothing built within about 30 m of the ring (the footprint is wrong or the building is gone).

Two edge cases:
- If the nearest building is not a home but a home stands within about 30 m and no other red address dot is nearer to that home, call likely home and say so in the note (for example "church; house beside it has no other point").
- If the ring sits in a yard, drive or road and a dwelling within about 40 m has no red address dot of its own, that dwelling is this address: call it (home or likely home) and say "point off the house" in the note.
- Use no building only when no such dwelling exists: the outlined building is gone (empty lot, bare pad, rubble, burned or collapsed ruin) or there never was one. Say which in the note (for example "building gone, bare pad under outline").
- If several red dots cluster on one non-home building (a school, a mine site), call non-home.

extra_homes: the number of other dwellings (houses or mobile homes) within about 30 m of the ring that have no red address dot of their own, as a whole number (0 if none). A second mobile home or a house behind the main one counts; garages, sheds and campers do not.
units: if the address's building is a home, how many housing units it appears to hold (1 for a single house or mobile home; 2 or more only with clear signs such as two front doors, two meters or stairs to separate entrances, or an apartment building). Leave empty if the call is not home or likely home.
same_building_dots: the number of OTHER red address dots that sit on or right beside the same building as this address (0 if none). Several dots on one single-family house suggest duplicate points; several on an apartment building are normal.
best_view: the view that decided it (ortho, oblique, naip or none).
note: up to 12 words on what you see (for example "brick church with steeple and paved lot"). No street addresses, business names or personal details.

Be conservative and consistent:
- Use home only with clear residential cues.
- Mobile homes with no visible vehicle or drive go to likely home.
- Structures that could equally be a cabin or a shed, and campers or RVs, go to unclear.
- A detached garage or shed beside a house belongs to the house: if the ring is on the garage and the house is the address's main building, call home.

Output: write {{aicheck}}/unchecked_calls_<N>.csv with header key,call,extra_homes,units,same_building_dots,best_view,note, one row per key in your batch file. Quote notes that contain commas (use Python's csv module). Append as you go, at least every 10 panels, so progress isn't lost. If the file already exists when you start, skip keys already in it. Before finishing, check with a short script that every batch key has exactly one row and every call is one of the five allowed words and extra_homes and same_building_dots are whole numbers. Leave no helper scripts behind in the work folder.

Report back briefly: the count of each call, any panels that failed to load, and the number of rows written.
