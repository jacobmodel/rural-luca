#!/bin/bash
# Run the pipeline for one county, step by step.
#   ./run.sh configs/martin_ky.json            # all steps in order
#   ./run.sh configs/martin_ky.json lidar merge  # only the named steps
# Environment (all optional):
#   PYTHON       Python with requirements.txt installed (default: python)
#   PDAL_PYTHON  Python with PDAL bindings for the lidar step (default: $PYTHON; see envs/pdal.yml)
#   HTTPS_PROXY / CURL_CA_BUNDLE  passed on to GDAL, pyarrow and requests if your network needs them
# Steps marked KY use Kentucky-only data (KyFromAbove); see README before running them elsewhere.
set -euo pipefail
ROOT=$(cd "$(dirname "$0")" && pwd)
CFG=${1:?usage: run.sh <config.json> [step ...]}; shift
export RL_CONFIG=$(cd "$(dirname "$CFG")" && pwd)/$(basename "$CFG")
PY=${PYTHON:-python}; export PDAL_PYTHON=${PDAL_PYTHON:-$PY}
export GDAL_DISABLE_READDIR_ON_OPEN=EMPTY_DIR
if [ -n "${HTTPS_PROXY:-}" ]; then export GDAL_HTTP_PROXY=${GDAL_HTTP_PROXY:-$HTTPS_PROXY}; fi
P=$ROOT/pipeline
cfg() { $PY -c "import sys; sys.path.insert(0,'$P'); from rlconfig import load; C=load(); print($1)"; }
OUT=$(cfg "C.OUT"); W=$OUT/work

step() {
  echo "=== $1  $(date +%T)"
  case $1 in
    overture) $PY $P/s01_overture.py ;;                 # Overture: county, buildings, addresses (NAD), roads
    fema)     $PY $P/s02_fema.py ;;                     # FEMA USA Structures
    census)   $PY $P/s03_census.py ;;                   # LUCA block counts + 2020 TIGER blocks
    county)   $PY $P/s04_county_zone.py ;;              # county polygon, search zone, lidar work tiles
    indexes)  $PY $P/s05_ky_indexes.py ;;               # KY: KyFromAbove ortho/lidar tile indexes, oblique EO
    score)    $PY $P/s06_score.py ;;                    # addresses vs footprints vs FEMA (30 m)
    luca)     $PY $P/s07_luca_cmp.py ;;                 # block-level LUCA comparison
    lidar)    bash $P/lidar_run.sh ;;                   # KY: roofs from Phase 3 COPC (longest step)
    merge)    $PY $P/s09_merge_lidar.py ;;              # lidar vs footprints/addresses; queue l; road flag
    cand)     $PY $P/s10_candidates.py ;;               # queues a, b, e; model targets
    weights)  W8=$(cfg "C.model.weights"); case $W8 in /*) ;; *) W8=$ROOT/$W8;; esac
              [ -f "$W8" ] || { mkdir -p "$(dirname "$W8")"; curl -fL -o "$W8" "$(cfg "C.model.weights_url")"; } ;;
    detect)   step weights; $PY $P/s12_detect.py all ;; # building model around a and e spots
    model)    $PY $P/s13_model_merge.py ;;              # model buildings; queue m; e confirmation
    blocks)   $PY $P/s14_blocks_fema.py ;;              # LUCA comparison with confirmed FEMA buildings
    chips)    $PY $P/s11_chips.py all ;;                # 60 m image views (obliques are KY)
    basemap)  $PY $P/s15_basemap.py ;;                  # KY: web basemap from the 3-inch ortho
    review)   $PY $P/s16_review_sets.py sample; $PY $P/s16_review_sets.py lidar
              $PY $P/s16_review_sets.py em; $PY $P/s16_review_sets.py aicheck; $PY $P/s16_review_sets.py aicheck_p
              $PY $P/review_panels.py $W/review2/keys.csv $W/review2/panels
              $PY $P/review_panels.py $W/aicheck/keys_all.csv $W/aicheck/panels
              $PY $P/review_panels.py $W/aicheck/keys_p.csv $W/aicheck/panels ;;
    aicheck)  $PY $P/s17_aicheck.py ;;                  # merge the full AI check (W/aicheck/calls_*.csv); homes per block
    site)     $PY $ROOT/site/build_site.py ;;
    review_bl) $PY $P/s16_review_sets.py aicheck_bl     # b and l AI-check batches (needs the site's cand.json)
              $PY $P/review_panels.py $W/aicheck/keys_bl.csv $W/aicheck/panels ;;
    exports)  $PY $ROOT/site/exports.py ;;              # candidates.csv, blocks.csv, GeoPackage zip, worklist numbers
    adds)     $PY $P/s18_adds.py keys; $PY $P/s11_chips.py hires  # KY: possible adds at full detail (needs exports)
              $PY $P/s18_adds.py panels; $PY $P/s18_adds.py strips; $PY $P/s18_adds.py batches ;;
    rank)     $PY $P/s18_adds.py rank; $PY $ROOT/site/exports.py ;;  # review order from W/aicheck/adds_calls_*.csv
    *) echo "unknown step $1"; exit 1 ;;
  esac
}
STEPS=${*:-overture fema census county indexes score luca lidar merge cand detect model blocks chips basemap review aicheck site review_bl exports adds rank}
for s in $STEPS; do step $s; done
echo "done: $STEPS"
