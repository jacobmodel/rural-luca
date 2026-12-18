"""Sprite sheets for the page, and the fields that point into them.
  pack.py views   adds block and census_le_county to site/data/parcels.json, and the headline figures (`head`:
                  weighted extra units on parcels called add, only in blocks with census_le_county) to stats.json;
                  adds sh/si and cs/ci for the shown units (called add or check, or a possible delete), in key order;
                  packs site/views/<key>.webp into site/sheets/s<sh>.webp (16 units a sheet, unit si at y = si*512);
                  removes site/views
  pack.py cviews  packs the clean county photo (left 1024 px panel of work/cviews/<key>.webp) into
                  site/cvs/c<cs>.webp (8 units a sheet, 2 x 4 cells, cell ci at x = (ci%2)*1024, y = (ci//2)*1024)
census_le_county: the block's Census count is at most the larger of its address points and Assessor residential units.
usage: R=out/palmdale_ca python pack.py views|cviews"""
import json, os, shutil, sys
import pandas as pd, geopandas as gpd
from PIL import Image
R = os.environ.get('R', 'out/palmdale_ca'); S = R + '/site'; U = 32611; PJ = S + '/data/parcels.json'
PS = json.load(open(PJ)); shown = [p for p in PS if p.get('luca_action') in ('add', 'check') or p.get('gone') == 'yes']

def views():
    smp = pd.read_csv(R + '/work/sample.csv', dtype={'ain': str}).set_index('key')
    P = gpd.read_parquet(R + '/data/parcels.parquet').to_crs(U).set_index('AIN')
    B = gpd.read_parquet(R + '/work/blocks_cmp.parquet').to_crs(U)
    pt = gpd.GeoDataFrame(geometry=P.loc[smp.loc[[p['key'] for p in PS], 'ain']].geometry.representative_point().values, crs=U)
    j = gpd.sjoin(pt, B, predicate='within'); j = j[~j.index.duplicated()].reindex(pt.index)
    for p, (_, b) in zip(PS, j.iterrows()):
        p['block'] = b.GEOID20 if isinstance(b.GEOID20, str) else None
        p['census_le_county'] = bool(b.luca <= max(b.addr, b.asr_res)) if p['block'] else None
    a = pd.DataFrame(PS); a = a[(a.luca_action == 'add') & a.census_le_county.eq(True)]
    st = json.load(open(S + '/data/stats.json')); st['head'] = {}
    for t, m in [('likely', a.lived_in >= 4), ('possible', a.lived_in == 3)]:
        st['head'][t] = round(float((a[m].extra * a[m].w).sum())); st['head'][t + '_checked'] = int(a[m].extra.sum())
    json.dump(st, open(S + '/data/stats.json', 'w'), indent=1)
    os.makedirs(S + '/sheets', exist_ok=True)
    for i, p in enumerate(shown): p.update(sh=i // 16, si=i % 16, cs=i // 8, ci=i % 8)
    for n in range(0, len(shown), 16):
        im = Image.new('RGB', (1552, 16 * 512), 'white')
        for p in shown[n:n + 16]: im.paste(Image.open(f"{S}/views/{p['key']}.webp").convert('RGB'), (0, p['si'] * 512))
        im.save(f'{S}/sheets/s{n // 16}.webp', quality=80, method=5)
    json.dump(PS, open(PJ, 'w'), separators=(',', ':'))
    shutil.rmtree(S + '/views')
    print(len(shown), 'units,', (len(shown) + 15) // 16, 'sheets')

def cviews():
    os.makedirs(S + '/cvs', exist_ok=True)
    for n in range(0, len(shown), 8):
        Q = shown[n:n + 8]; im = Image.new('RGB', (2048, (len(Q) + 1) // 2 * 1024), 'white')
        for p in Q: im.paste(Image.open(f"{R}/work/cviews/{p['key']}.webp").convert('RGB').crop((0, 0, 1024, 1024)), (p['ci'] % 2 * 1024, p['ci'] // 2 * 1024))
        im.save(f'{S}/cvs/c{n // 8}.webp', quality=74, method=5)
    print(len(shown), 'units,', (len(shown) + 7) // 8, 'county sheets')

{'views': views, 'cviews': cviews}[sys.argv[1]]()
