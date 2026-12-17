# Step 8b. Re-run lidar tiles that no worker finished (e.g. after repeated network errors).
# usage: s08b_lidar_fill.py plan      -> W/lidar_missing_idx.json (tile indices with no output line)
#        s08b_lidar_fill.py k N       -> processes its share of the missing tiles into D/lidar_f{k}.jsonl
import sys, os, json, glob
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rlconfig import load, d, w
C = load()
T = json.load(open(d(C, 'lidar_tiles.json'))); MF = w(C, 'lidar_missing_idx.json')
if sys.argv[1] == 'plan':
    done = set()
    for f in glob.glob(d(C, 'lidar_w*.jsonl')) + glob.glob(d(C, 'lidar_f*.jsonl')):
        for l in open(f):
            try: done.add(json.loads(l)['t'])
            except Exception: pass
    miss = [i for i in range(len(T)) if i not in done]; json.dump(miss, open(MF, 'w')); print('missing tiles', len(miss))
else:
    from s08_lidar import run_tile
    M = json.load(open(MF)); k, N = int(sys.argv[1]), int(sys.argv[2])
    with open(d(C, f'lidar_f{k}.jsonl'), 'a') as f:
        for i in M[k::N]: run_tile(i, T, f)
    print('fill', k, 'done')
