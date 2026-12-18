# Martin County pilot: one-off scripts

Kept for the record. These ran once in the Martin County pilot and are not part of the pipeline in `rural_luca/`.
They are archived as they were: they import the pilot's `rlconfig.py` (kept here) and read the pilot's config
layout, so they will not run against the current configs without changes.

| Script | What it did |
|---|---|
| `s16_review_sets.py` | The pilot's review sets. Modes `sample` (40 a + 30 b spots for the first hand review), `em` (30 e + every m spot for the second check) and `lidar` (30 l spots) are pilot-only; modes `aicheck`, `aicheck_bl`, `aicheck_p` are now step `review`. |
| `sample_sheets.py` | Contact sheets for the first hand review (`W/sample.csv`) |
| `eval/det_pilot.py`, `det_eval.py`, `det_summary.py`, `det_sheet.py` | Model pilot: test sets, four source/resolution settings, scores and example sheets, used to choose the ortho at 0.3 m |

Their results are in `data/martin_ky/` (`sample.csv`, `review.csv`, `review_l.csv`, `review2_*.csv`).
