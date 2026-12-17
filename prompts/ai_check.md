# AI check: reviewer instructions

These are the instructions given to the AI checker (a vision-capable model that can open image files) for each
batch of review panels. The same wording was used for the Martin County check. Panels come from
`pipeline/review_panels.py`; key lists and batches from `pipeline/s16_review_sets.py`. Replace the bracketed
parts. Run one checker per batch so each sees about 200 panels.

---

You are AI-checking aerial-image review panels for a housing study in [County, State]: decide, from imagery only,
what is at each spot. Local files only; no web access needed. Your batch is number [N].

**Files**
- Keys for your batch: `[out_dir]/work/aicheck/batch_[N].csv` (columns `key,label`; about 200 rows).
- Panels: `[out_dir]/work/aicheck/panels/<key>.jpg`. Open every panel in your batch; do not guess from names or labels.

**What a panel shows.** Each panel is one row of six views of the same spot, each 60 m across:
- NAIP [year] (summer, 60 cm, often blurry and leafy);
- the 3-inch leaf-off ortho (the sharpest top-down view);
- four 3-inch oblique photos (forward, backward, left, right) that show walls, doors, porches, skirting and vehicles.

The spot is the magenta ring at the centre of every view.

**Overlays.** Yellow = existing building footprints; cyan = FEMA structure outlines; orange = lidar roofs;
green = an automated building model's outlines; red dots = address points. In the obliques, outlines are
projected at ground level, so they can sit beside or below a roof rather than on it. Overlays can be wrong
(footprints off their building, model outlines on roads or gravel). Judge the imagery, not the overlays.

**Two kinds of key**
1. Keys starting with `e`: a FEMA "residential" structure with no address point within 30 m.
   Question: what is the structure under the magenta ring?
2. Keys starting with `a`: an address point (the ring) with no existing building footprint within 30 m.
   Questions: is there a home within about 30 m of the ring? And, if any green outline is within about 30 m,
   is the nearest one a real building?

**Calls** (use exactly these words in `call`)
- `home`: clearly a dwelling, a house or mobile home with residential cues (driveway, cars, porch, steps,
  skirting, yard, mailbox, laundry, play equipment).
- `likely home`: probably a dwelling but some doubt (partly hidden, could be a large shed).
- `unclear`: can't tell (hidden by trees or shade, or too ambiguous).
- `non-home`: a building that isn't a dwelling, such as a garage, shed, barn, storage trailer or container,
  commercial, church, school or industrial building.
- `no building`: nothing built there, such as an empty pad, road, field, woods or rubble.

**`model_outline`** (for `a` keys only)
- `building`: the nearest green outline within about 30 m is on a real structure.
- `not a building`: it is on road, gravel, bare ground or vegetation.
- `none visible`: there is no green outline within about 30 m.

Leave it empty for `e` keys.

**`best_view`**: the view that decided it (`ortho`, `oblique`, `naip` or `none`).

**`note`**: up to 12 words on what you see (for example "single-wide mobile home, skirting, car in drive").
No street addresses or personal details.

**Be conservative and consistent.**
- Use `home` only with clear residential cues.
- Mobile homes with no visible vehicle or drive go to `likely home`.
- Structures that could equally be a cabin or a shed, and campers or RVs, go to `unclear`.
- Don't let the panel's label push you toward "home".

**Output.** Write `[out_dir]/work/aicheck/calls_[N].csv` with header `key,call,model_outline,best_view,note`,
one row per key in your batch file. Quote notes that contain commas. Append as you go, at least every 10 panels,
so progress isn't lost. If the file already exists when you start, skip keys already in it.

**Report back** briefly: the count of each call for `e` keys and for `a` keys, `model_outline` counts for `a`
keys, any panels that failed to load, and the number of rows written.

---

## Footprint and lidar keys (b, l)

The Martin County b and l spots (`s16_review_sets.py aicheck_bl`: `batch_bl_[N].csv`, 6 batches of about 174) were
checked by a second AI model with the instructions above, changed as follows:

- **Two kinds of key** becomes:
  1. Keys starting with `b`: an existing building footprint (40 m² or more) with no address point within 30 m.
     Question: what is the building under the magenta ring?
  2. Keys starting with `l`: a lidar roof (a raised flat hard surface found in the lidar) that is on no footprint
     map and has no address point within 30 m. Question: what is under the magenta ring? Bridges, rock faces,
     parked trailers and equipment are common here.
- `non-home` also covers bridges; `no building` also covers rock.
- `model_outline`: leave empty for every key.
- Added to **Be conservative and consistent**: "A detached garage or shed beside a house is `non-home`: call the
  structure under the ring, not its neighbour."
- **Output**: `[out_dir]/work/aicheck/calls_bl_[N].csv`, same header. Before finishing, check with a short script
  that every batch key has exactly one row and every call is one of the five allowed words.
- **Report back**: the count of each call for `b` keys and for `l` keys, any panels that failed to load, and the
  number of rows written.

---

## Notes

- The earlier "second reviewer" set in Martin (`review2`: 30 random `e` spots and the 53 `m` spots) used the
  same calls. For `m` keys the question was whether there is a home within about 30 m and whether the green
  outline nearest the ring is a real building. Its calls are in `data/martin_ky/review2_calls.csv`.
- The first check (`review.csv`, 70 spots, done by the AI session that ran the pilot, from the contact
  sheets of `pipeline/sample_sheets.py`) used older calls: `dwelling` / `unclear` /
  `none` for address spots, and `likely home` / `unclear` / `non-home` / `no building` for footprint spots.
  "Homes or likely homes" in the README counts `dwelling`, `home` and `likely home`.
- `pipeline/s17_aicheck.py` merges `calls_[N].csv` and `calls_bl_[N].csv` into `work/aicheck/calls_all.csv`;
  `site/build_site.py` shows each call in the site's viewer and `site/exports.py` turns it into a suggested action.
