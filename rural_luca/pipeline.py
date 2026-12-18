"""The step registry and runner.

A step is skipped when all its outputs exist (--force reruns it). Steps that need AI-check calls wait for them: the
step before writes the batches and a rendered PROMPT_<set>.md; an AI agent (or a person) writes the calls files;
the next run picks them up. A required check stops the run; an optional one is skipped with a note.
Steps marked `refresh` rewrite the exports when they finish, so the site always shows their result.
"""
import glob, importlib, os, shutil, time
from dataclasses import dataclass, field

from .checks import NeedsCalls


@dataclass
class Step:
    name: str
    does: str
    outputs: list                      # paths under out_dir; the step is done when all exist
    inputs: list = field(default_factory=list)   # for the plan: what it reads (paths under out_dir, or remote sources)
    needs: str = ''                    # calls files it waits for (glob under out_dir); '' = none
    optional: bool = False             # waiting for calls skips it instead of stopping the run
    default: bool = True               # part of a plain `run`
    refresh: bool = False              # rerun the exports afterwards
    network: str = ''                  # what it downloads

    def paths(self, C): return [p.format(C=C) for p in self.outputs]
    def done(self, C): return all(os.path.exists(C.out(p)) for p in self.paths(C))
    def waiting(self, C): return bool(self.needs) and not any(glob.glob(C.out(p)) for p in self.needs.split('|'))


STEPS = [
    Step('overture', 'county outline, buildings, address points, roads (Overture)', ['data/buildings.parquet', 'data/addresses.parquet', 'data/segments.parquet'],
         network='Overture S3 (bbox row filter)'),
    Step('fema', 'FEMA USA Structures for the county', ['data/fema.parquet'], network='FEMA ArcGIS feature service'),
    Step('census', 'LUCA block counts and 2020 blocks', ['data/blocks.gpkg'], network='Census LUCA file; TIGER blocks (statewide, cached)'),
    Step('county', 'county polygon, search zone, lidar work tiles', ['data/county.gpkg', 'data/zone.gpkg', 'data/lidar_tiles.json'], ['data/counties.parquet']),
    Step('indexes', 'KyFromAbove ortho, point cloud, DEM and oblique indexes', ['data/meta/ortho_index.gpkg', 'data/pc_names.json', 'data/eo.parquet'],
         ['data/county.gpkg'], network='KyFromAbove S3 listings and indexes (statewide, cached); oblique EO by bbox'),
    Step('score', 'distances between address points, footprints and FEMA', ['data/addr_scored.gpkg', 'data/bldg40_scored.gpkg'], ['data/fema.parquet', 'data/zone.gpkg']),
    Step('luca', 'Census units vs address points and footprints per block', ['data/blocks_cmp.gpkg', 'data/luca_cmp.json'], ['data/blocks.gpkg', 'data/addr_scored.gpkg']),
    Step('lidar', 'roofs from the lidar point cloud (PDAL workers; hours)', ['data/lidar_done.json'], ['data/lidar_tiles.json', 'data/pc_names.json'],
         network='KyFromAbove COPC point cloud (streamed)'),
    Step('merge', 'merge lidar roofs, final scores, queue l', ['work/lidar_scored.gpkg', 'work/addr_scored2.gpkg', 'work/bldg_scored2.gpkg', 'work/cand_l.csv'],
         ['data/lidar_w*.jsonl', 'data/addr_scored.gpkg']),
    Step('candidates', 'review queues a, b, e, p', ['work/cand_ab.csv', 'work/cand_a2.csv', 'work/cand_e.csv', 'work/cand_p.csv', 'work/det/targets.csv'],
         ['work/addr_scored2.gpkg', 'work/bldg_scored2.gpkg']),
    Step('chips', 'six 60 m views per spot (NAIP, ortho, obliques)', ['work/chips_done.json'], ['work/cand_*.csv'],
         network='NAIP (Planetary Computer), KyFromAbove ortho and oblique frames (windowed reads)'),
    Step('detect', 'building model on the ortho around queue a and e', ['work/det/targets_{C.model.source}_{C.model.res_m}.gpkg', 'work/det/fema_{C.model.source}_{C.model.res_m}.gpkg'],
         ['work/det/targets.csv', 'work/det/fema_noaddr.csv'], network='model weights (once); ortho (windowed reads)'),
    Step('model', 'merge model detections; queue m', ['work/det/model_bldg.gpkg', 'work/det/a_model.csv', 'work/det/e_scored.csv'], ['work/det/*_ortho_0.3.gpkg']),
    Step('blocks', 'confirmed FEMA structures per block', ['work/det/blocks_luca_fema.csv'], ['data/blocks_cmp.gpkg', 'work/det/e_scored.csv']),
    Step('basemap', 'ortho basemap tiles for the site', ['work/basemap_index.json'], ['data/meta/ortho_index.gpkg'], network='ortho overviews'),
    Step('review', 'AI-check sets for queues a, e, b, l, p', ['work/aicheck/keys_all.csv', 'work/aicheck/keys_bl.csv', 'work/aicheck/keys_p.csv'], ['work/chips/']),
    Step('aicheck', 'merge the AI calls', ['work/aicheck/block_homes.csv'], ['work/aicheck/calls_*.csv'], needs='work/aicheck/calls_*.csv'),
    Step('site', 'static site: sprites and map data', ['site/data/cand.json', 'work/stats.json'], ['work/chips/', 'work/aicheck/calls_all.csv']),
    Step('exports', 'worklists, block table, GeoPackage, bottom line', ['site/data/candidates.csv', 'site/data/blocks.csv'], ['site/data/cand.json']),
    Step('adds', 'sharp views and batches for the possible adds', ['work/aicheck/adds_keys.csv', 'work/aicheck/tags_batch_0.csv'], ['site/data/candidates.csv'],
         network='ortho, NAIP, oblique frames (windowed reads)'),
    Step('rank', 'occupancy order of the possible adds', ['work/aicheck/ranked_adds.csv'], ['work/aicheck/adds_calls*.csv'],
         needs='work/aicheck/adds_calls*.csv', optional=True, refresh=True),
    Step('tags', 'LUCA tags on the possible adds (final tagging)', ['work/aicheck/tags.csv'], ['work/aicheck/tags_calls*.csv'],
         needs='work/aicheck/tags_calls*.csv', optional=True, refresh=True),
    Step('unchecked', 'random sample of the unchecked address points', ['work/aicheck/unchecked_sample.csv', 'work/aicheck/unchecked_batch_0.csv'],
         ['work/addr_scored2.gpkg'], network='imagery for the sample chips'),
    Step('estimate', 'scale the sample calls to all unchecked points', ['work/aicheck/unchecked_est.json'], ['work/aicheck/unchecked_calls*.csv'],
         needs='work/aicheck/unchecked_calls*.csv', optional=True, refresh=True),
    Step('apartments', 'large footprints for the apartment check', ['work/aicheck/apartments.gpkg', 'work/aicheck/apartments_batch_0.csv'],
         ['work/bldg_scored2.gpkg', 'data/blocks_cmp.gpkg'], network='imagery for the chips'),
    Step('single_unit', 'gap for single-unit housing', ['work/aicheck/single_unit.json'], ['work/aicheck/apartments_calls*.csv', 'work/aicheck/unchecked_est.json'],
         needs='work/aicheck/apartments_calls*.csv', optional=True, refresh=True),
    Step('buildable', 'sweep screen: slope and tree cover per tile', ['work/sweep/tiles.parquet'], ['data/county.gpkg', 'data/segments.parquet'],
         default=False, network='KyFromAbove DEM overviews (windowed), ESA WorldCover (windowed)'),
    Step('sweep', 'building model over the kept tiles; unknown buildings', ['work/sweep/summary.json'], ['work/sweep/tiles.parquet'],
         default=False, refresh=True, network='ortho (windowed reads)'),
]
BY_NAME = {s.name: s for s in STEPS}


def select(names=None, start=None, stop=None, every=False):
    """Steps to run: the named ones, or the default ones (every=True: all) from `start` to `stop` inclusive."""
    if names: return [BY_NAME[n] for n in names]
    i = [s.name for s in STEPS].index(start) if start else 0
    j = [s.name for s in STEPS].index(stop) + 1 if stop else len(STEPS)
    return [s for s in STEPS[i:j] if s.default or every or s.name in (start, stop)]


def seed(C):
    """Copy the county's shipped files (config `seed`: {out path: repo path}) into the output folder if missing."""
    for dst, src in C.seed.items():
        d, s = C.out(dst), C.repo(src)
        if not os.path.exists(d) and os.path.exists(s):
            os.makedirs(os.path.dirname(d), exist_ok=True); shutil.copy(s, d); print('seeded', dst)


def execute(C, step):
    from .config import resolve_late
    resolve_late(C)
    importlib.import_module(f'.steps.{step.name}', __package__).run(C)


def run(C, steps, force=False):
    """Run steps in order. Returns the name of the step the run stopped at (waiting for calls), or None."""
    from .remote import gdal_env
    gdal_env(); seed(C)
    for d in (C.d(), C.w('det'), C.w('aicheck'), C.site_dir('data')): os.makedirs(d, exist_ok=True)
    for s in steps:
        if s.done(C) and not force:
            print(f'[{s.name}] done, skipped'); continue
        if s.waiting(C):
            msg = f'[{s.name}] waiting for AI-check calls: {s.needs} (see the PROMPT_*.md files in {C.w("aicheck")})'
            if s.optional: print(msg, '- skipped'); continue
            print(msg); return s.name
        print(f'[{s.name}] {s.does}', flush=True); t = time.time()
        try: execute(C, s)
        except NeedsCalls as e:
            print(f'[{s.name}] waiting for {e}', '- skipped' if s.optional else '')
            if s.optional: continue
            return s.name
        if s.refresh and BY_NAME['exports'].done(C): execute(C, BY_NAME['exports'])
        print(f'[{s.name}] finished in {time.time() - t:.0f} s', flush=True)
    return None


def plan(C, steps):
    """Text plan: the resolved settings and, per step, whether it is done, what it reads, writes and downloads."""
    keys = ['fips', 'county_name', 'name', 'OUT', 'CACHE', 'bbox', 'metric_crs', 'proj_crs', 'workers']
    out = [f'{k:12} {C[k]}' for k in keys]
    out += [f'{"luca_url":12} {C.census.luca_url}', f'{"tiger":12} {C.census.tiger_blocks_url}',
            f'{"naip":12} {C.naip.year}, search box {C.naip.search_bbox}', f'{"obliques":12} {C.obliques.eo_gpkgs or "chosen by step indexes"}', '']
    for s in steps:
        st = 'done' if s.done(C) else 'waiting for calls' if s.waiting(C) else 'to run'
        out.append(f'{s.name:12} [{st}] {s.does}' + ('' if s.default else ' (optional, run with --only)'))
        if s.inputs: out.append(f'{"":12}   in:  {", ".join(s.inputs)}')
        out.append(f'{"":12}   out: {", ".join(s.paths(C))}')
        if s.needs: out.append(f'{"":12}   needs calls: {s.needs}')
        if s.network: out.append(f'{"":12}   downloads: {s.network}')
    return '\n'.join(out)


def remote_checks(C):
    """A few small requests that show the county's sources are there, without downloading them: the LUCA file
    (HEAD), the FEMA structure count, the KyFromAbove DEM listing (statewide, cached) for tiles around the county,
    one DEM tile's header, and the oblique seasons listing. Tile counts use a box around the county's interior
    point sized from its land area (the outline comes later, from step overture)."""
    import math
    from pyproj import Transformer
    from . import geo, kyfromabove as ky
    from .remote import exists, gdal_env, get_json
    gdal_env(); out = []

    def check(label, f):
        try: out.append(f'{label:28} {f()}')
        except Exception as e: out.append(f'{label:28} FAILED: {type(e).__name__}: {str(e)[:160]}')
    check('LUCA file', lambda: f'{"found" if exists(C.census.luca_url) else "NOT FOUND"}: {C.census.luca_url}')
    check('FEMA structures', lambda: get_json(C.fema.query_url, where=f"FIPS='{C.fips}'", returnCountOnly='true', f='json', tries=1)['count'])
    x, y = Transformer.from_crs(4326, C.proj_crs, always_xy=True).transform(*C.interior)
    half = 0.5 * math.sqrt(C.land_sqmi) * 1609.344 * C.FT       # a square of the county's land area, in proj units
    L = C.lidar; tiles = [geo.ky_tile_name(r, c) for r, c in geo.ky_tiles((x - half, y - half, x + half, y + half), L.grid, L.name_row0, L.name_col0)]

    def dem():
        keys = ky.dem_keys(C); have = [t for t in tiles if t in keys]
        return f'{len(have)} of {len(tiles)} tiles in a square of the county\'s area around its interior point are listed ({len(keys)} statewide)'
    check('DEM listing', dem)

    def header():
        import rasterio
        name = geo.ky_tile_name(*geo.ky_tile(x, y, L.grid, L.name_row0, L.name_col0)); key = ky.dem_keys(C).get(name)
        if not key: return f'{name}: no DEM key'
        with rasterio.open('/vsicurl/' + C.dem.base_url + key) as r:
            return f'{key}: {r.width}x{r.height}, {r.crs.to_string() if r.crs else "?"}, overviews {r.overviews(1)}'
    check('DEM tile at interior point', header)
    check('oblique seasons', lambda: ', '.join(sorted(ky.oblique_seasons(C))))
    return '\n'.join(out)
