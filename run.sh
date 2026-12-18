#!/bin/bash
# Run the pipeline for one Kentucky county. A thin wrapper around `python -m rural_luca run`.
#   ./run.sh 21115                     # Johnson County, every default step (done steps are skipped)
#   ./run.sh 21159 --from site         # Martin County, from step site on
#   ./run.sh johnson plan              # the plan: settings, steps, inputs and outputs; downloads nothing
# Environment (optional): PYTHON (default python), PDAL_PYTHON (Python with PDAL for step lidar; envs/pdal.yml).
set -euo pipefail
cd "$(dirname "$0")"
COUNTY=${1:?usage: run.sh <fips|name|config.json> [plan|run options]}; shift
CMD=run; if [ "${1:-}" = plan ]; then CMD=plan; shift; fi
exec "${PYTHON:-python}" -m rural_luca "$CMD" "$COUNTY" "$@"
