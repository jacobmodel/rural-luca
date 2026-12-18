"""Kentucky input, general method. Runs the lidar workers (rural_luca/lidar_worker.py) in the PDAL environment
($PDAL_PYTHON, see envs/pdal.yml): `workers` processes over the work tiles, each restarted up to `restarts` times and
killed if its output has not grown for `stall_minutes` (network reads can hang); then a fill pass with `fill_workers`
over any tiles still missing. Workers skip tiles already written, so the step resumes where it stopped. Worker logs: W/lidar_<pass><k>.log.
out: D/lidar_w*.jsonl, D/lidar_f*.jsonl, W/lidar_missing_idx.json, D/lidar_done.json (only once no tile is missing)
"""
import json, os, subprocess, sys, time

from ..config import ROOT, save_resolved
from ..lidar_worker import done_tiles


def missing(C):
    tiles = json.load(open(C.d('lidar_tiles.json'))); done = done_tiles(C)
    miss = [i for i in range(len(tiles)) if i not in done]
    json.dump(miss, open(C.w('lidar_missing_idx.json'), 'w')); print('missing tiles', len(miss), 'of', len(tiles), flush=True)
    return miss


def supervise(C, cfg, mode, n):
    """Run n workers of one pass; restart a worker that exits early or stalls."""
    py = os.environ.get('PDAL_PYTHON') or sys.executable; L = C.lidar
    env = dict(os.environ, OMP_NUM_THREADS='1', OPENBLAS_NUM_THREADS='1', PYTHONPATH=ROOT + os.pathsep + os.environ.get('PYTHONPATH', ''))
    start = lambda k: subprocess.Popen([py, '-m', 'rural_luca.lidar_worker', cfg, mode, str(k), str(n)], env=env, cwd=ROOT,
                                       stdout=open(C.w(f'lidar_{mode}{k}.log'), 'a'), stderr=subprocess.STDOUT)
    procs = {k: start(k) for k in range(n)}; tries = {k: 1 for k in range(n)}; began = {k: time.time() for k in range(n)}
    while procs:
        time.sleep(10)
        for k, p in list(procs.items()):
            out = C.d(f'lidar_{mode}{k}.jsonl')
            last = max(began[k], os.path.getmtime(out) if os.path.exists(out) else 0)
            if p.poll() is None and time.time() - last > L.stall_minutes * 60:
                print(f'kill stalled worker {mode}{k}', flush=True); p.kill(); p.wait()
            if p.poll() is None: continue
            if p.returncode == 0 or tries[k] >= L.restarts:
                print(f'worker {mode}{k}', 'done' if p.returncode == 0 else 'gave up', flush=True); del procs[k]
            else:
                tries[k] += 1; time.sleep(5); procs[k] = start(k); began[k] = time.time()


def run(C):
    cfg = save_resolved(C)
    supervise(C, cfg, 'w', C.lidar.workers)
    if missing(C): supervise(C, cfg, 'f', C.lidar.fill_workers)
    if not missing(C): json.dump(dict(tiles=len(json.load(open(C.d('lidar_tiles.json'))))), open(C.d('lidar_done.json'), 'w'))
    else: print('some lidar tiles are still missing: run the step again (it resumes)')
