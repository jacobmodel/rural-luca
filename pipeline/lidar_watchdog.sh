#!/bin/bash
# Optional. Kill a lidar worker whose output file has not grown for 6 minutes; lidar_run.sh restarts it and
# it skips tiles already done. usage: lidar_watchdog.sh <out_dir>/data <N workers> <lidar_run log file>
D=$1; N=$2; LOG=$3
while ! grep -q ALLDONE "$LOG" 2>/dev/null; do
  now=$(date +%s)
  for k in $(seq 0 $((N-1))); do
    f=$D/lidar_w$k.jsonl; [ -f "$f" ] || continue; age=$(( now - $(stat -c %Y "$f") ))
    pid=$(pgrep -f "s08_lidar.py $k $N" | head -1)
    if [ -n "$pid" ] && [ $age -gt 360 ]; then
      st=$(stat -c %Y /proc/$pid 2>/dev/null || echo $now)
      if [ $(( now - st )) -gt 360 ]; then echo "$(date +%T) kill w$k pid $pid (stale ${age}s)"; kill $pid; fi
    fi
  done
  sleep 60
done
echo WATCHDOG_END
