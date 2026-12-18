"""python -m rural_luca <command> [county] [options]

  run   [county] [--from STEP] [--to STEP] [--only STEP ...] [--force] [--workers N] [--out DIR]
  plan  [county] [--check-remote]      resolved settings and every step's inputs, outputs and state; no downloads
                                       (--check-remote: a few small requests to show the sources are there)
  steps                                the step list
  config [county]                      the resolved config as JSON

county: a FIPS code (21115), a county name (johnson) or a config file; default $RL_CONFIG, then Martin (21159).
"""
import argparse, json, sys

from . import pipeline
from .config import load


def main(argv=None):
    ap = argparse.ArgumentParser(prog='python -m rural_luca', description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('command', choices=['run', 'plan', 'steps', 'config'])
    ap.add_argument('county', nargs='?')
    ap.add_argument('--from', dest='start'); ap.add_argument('--to', dest='stop'); ap.add_argument('--only', nargs='+')
    ap.add_argument('--force', action='store_true', help='rerun steps whose outputs exist')
    ap.add_argument('--all', action='store_true', help='include the optional steps (buildable, sweep)')
    ap.add_argument('--workers', type=int); ap.add_argument('--out', help='output folder (default out/<name>)')
    ap.add_argument('--check-remote', action='store_true')
    a = ap.parse_args(argv)
    for n in [a.start, a.stop, *(a.only or [])]:
        if n and n not in pipeline.BY_NAME: ap.error(f'unknown step {n!r}; see: python -m rural_luca steps')
    if a.command == 'steps':
        for s in pipeline.STEPS: print(f'{s.name:12} {s.does}' + ('' if s.default else '  (optional: --only or --all)'))
        return 0
    C = load(a.county, a.out)
    if a.workers: C.workers = a.workers
    steps = pipeline.select(a.only, a.start, a.stop, a.all)
    if a.command == 'config': print(json.dumps(C, indent=1, default=str)); return 0
    if a.command == 'plan':
        print(pipeline.plan(C, steps))
        if a.check_remote: print('\nremote checks\n' + pipeline.remote_checks(C))
        return 0
    stopped = pipeline.run(C, steps, a.force)
    if stopped: print(f'stopped at {stopped}: add the calls, then rerun with --from {stopped}'); return 2
    return 0


if __name__ == '__main__':
    sys.exit(main())
