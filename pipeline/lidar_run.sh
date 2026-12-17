#!/bin/bash
# Run the lidar step: N workers in parallel, each restarted up to 30 times (it skips tiles already written),
# then a fill pass over any tiles still missing. Uses $PDAL_PYTHON (a Python with PDAL bindings; see envs/pdal.yml).
# Optional: run pipeline/lidar_watchdog.sh alongside to kill workers that stall on a network read.
set -u
HERE=$(cd "$(dirname "$0")" && pwd)
PY=${PDAL_PYTHON:-python}
N=$($PY -c "import sys; sys.path.insert(0,'$HERE'); from rlconfig import load; print(load().lidar.workers)")
NF=$($PY -c "import sys; sys.path.insert(0,'$HERE'); from rlconfig import load; print(load().lidar.fill_workers)")
for k in $(seq 0 $((N-1))); do
  ( for a in $(seq 1 30); do
      OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 $PY "$HERE/s08_lidar.py" $k $N 2>&1 | grep -v PROJ | grep -q "worker $k done" && break
      sleep 5
    done; echo "worker $k exit" ) &
done
wait; echo ALLDONE
$PY "$HERE/s08b_lidar_fill.py" plan
for k in $(seq 0 $((NF-1))); do OMP_NUM_THREADS=1 $PY "$HERE/s08b_lidar_fill.py" $k $NF & done
wait; $PY "$HERE/s08b_lidar_fill.py" plan; echo FILLDONE
