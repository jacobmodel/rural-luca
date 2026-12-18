# Palmdale, California pilot (work in progress)

Palmdale city plus unincorporated land east to Lake Los Angeles: 221 sq mi, 2,577 blocks, 64,678 housing units
on the Census LUCA list. Public county data and 2023 lidar flag parcels with more homes than addresses; an AI
check of aerial views sorts each flagged parcel.

Status: the scripts here are the ones used for the pilot, being made re-runnable (paths come from `$R`, the run
directory). The run order, commands and timings are still to be written up. Data, images and downloads are not
included.

Rough order: `area.py` → `fetch.py` / `parcels.py` → `lidar_ept.py` → `leads.py` → `sample.py` → `views.py` →
AI check (`prompts/ai_check.md`) → `county_views.py` / `county_base.py` → `cands.py`, `apr.py`, `apr_fix.py` →
pinpoint (`pin_imgs.py`, `pin_batches.py`, `prompts/pinpoint.md`, `merge_pins.py`) → `blocks.py`, `build_site.py`,
`pack.py`, `tiles.py`.

Sources: see `SOURCES.md` at the top of the repo (Palmdale entries to be added).
