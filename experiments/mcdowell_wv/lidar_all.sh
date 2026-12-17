#!/bin/bash
# (session-specific CA bundle and interpreter paths replaced with $PDAL_PYTHON for publication)
# runs N workers; each restarts (resuming) if PDAL aborts on a failed read
D=$1; N=$2
for k in $(seq 0 $((N-1))); do
  ( for a in $(seq 1 30); do
      OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 ${PDAL_PYTHON:-python} -I $D/scripts/lidar_worker.py $D/data/lidar_tiles.json $D/data/lidar_w$k.jsonl $k $N 2>&1 | grep -v PROJ | grep -q "worker $k done" && break
      sleep 5
    done; echo "worker $k exit" ) &
done
wait; echo ALLDONE
