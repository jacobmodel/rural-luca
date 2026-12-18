"""Fold the 4-inch re-check (calls2_*.csv) into the site data: parcel calls, estimate, overlay candidates, and image sheets.
Keeps the first (60 cm NAIP) call as note1/action1/extra1/lived1 for comparison.
Writes $R/site/data/{parcels,stats}.json, $R/site/sheets/, $R/site/cvs/ and $R/work/cands_shown.json; then run cand_ll.py.
usage: R=out/palmdale_ca python recheck.py"""
import json, os, glob, re, sys
import numpy as np, pandas as pd
from PIL import Image
R = os.environ.get('R', 'out/palmdale_ca'); S = R + '/site'
def read(pat):
    out = []
    for f in sorted(glob.glob(pat)):
        try: out.append(pd.read_csv(f, dtype=str, keep_default_na=False))
        except Exception:
            sys.path.insert(0, 'src'); from readcalls import read as rc; out.append(rc(f).astype(str))
    return pd.concat(out).drop_duplicates('key', keep='last').set_index('key')
C = read(R + '/work/calls2_*.csv')
PS = json.load(open(S + '/data/parcels.json')); V = json.load(open(R + '/work/cands_all.json'))
num = lambda v, d=0: int(float(v)) if str(v).strip() not in ('', 'nan', 'None') else d
miss = [p['key'] for p in PS if p['key'] not in C.index]; print('missing calls', len(miss), miss[:10])
for p in PS:
    k = p['key']
    if k not in C.index: continue
    r = C.loc[k]
    p.update(note1=p.get('note'), action1=p.get('luca_action'), extra1=p.get('extra'), lived1=p.get('lived_in'))
    p.update(dwellings=num(r.dwellings), known=num(r.known), extra=num(r.extra), extra_type=r.extra_type.strip().lower(), lived_in=num(r.lived_in, 1),
             luca_action=r.luca_action.strip().lower(), gone=r.gone.strip().lower(), confidence=r.confidence.strip().lower(), note=r.note.strip(), flag='')
    if p['luca_action'] not in ('add', 'check', 'no action'): p['luca_action'] = 'no action'
    if p['extra'] >= 5: p['flag'] = 'multi-unit site'; p['luca_action'] = 'check'
    if p['gone'] == 'yes' and re.search(r'non-?residential|school|church|commercial', p['note'], re.I): p['gone'] = 'no'
    v = V.get(k)
    if v is not None:
        ids = {int(x) for x in re.findall(r'\d+', r.ids)} & {b['id'] for b in v['b']}
        pl = [[int(float(a)), int(float(b))] for a, b in re.findall(r'(-?[\d.]+)\s+(-?[\d.]+)', r.pins)]
        pl = [q for q in pl if 0 <= q[0] < 1024 and 0 <= q[1] < 1024]
        if p['extra'] > 0 and (ids or pl):
            for b in v['b']: b['c'] = int(b['id'] in ids)
            v['pin'] = pl; v['src'] = 'check'
        else: v['src'] = 'rule'
        v['ai'] = dict(label=r.label.strip(), why=r.note.strip())
        if any(x['src'].startswith('LA County (EPIC') for x in v['pm']): v['pm'] = [x for x in v['pm'] if x['src'] != 'LA County']
    p.pop('clat', None); p.pop('clon', None); p.pop('pin_seen', None)
g = pd.DataFrame(PS)
a = g[g.luca_action == 'add']
T = lambda m: m
est = {t: float((a[m].extra * a[m].w).sum()) for t, m in [('likely', a.lived_in >= 4), ('possible', a.lived_in == 3)]}
est_raw = {t: int(a[m].extra.sum()) for t, m in [('likely', a.lived_in >= 4), ('possible', a.lived_in == 3)]}
cl = a[a.census_le_county == True]
head = dict(likely=int(round((cl[cl.lived_in >= 4].extra * cl[cl.lived_in >= 4].w).sum())), possible=int(round((cl[cl.lived_in == 3].extra * cl[cl.lived_in == 3].w).sum())),
            likely_checked=int(cl[cl.lived_in >= 4].extra.sum()), possible_checked=int(cl[cl.lived_in == 3].extra.sum()))
st = json.load(open(S + '/data/stats.json'))
st['est1'], st['est_raw1'], st['head1'] = st['est'], st['est_raw'], st['head']
st.update(est=est, est_raw=est_raw, head=head, gone=int((g.gone == 'yes').sum()),
          types=g[g.luca_action == 'add'].groupby('extra_type').extra.sum().astype(int).to_dict(),
          juris={n: dict(likely=float((a[(a.in_city == k) & (a.lived_in >= 4)].extra * a[(a.in_city == k) & (a.lived_in >= 4)].w).sum()),
                         possible=float((a[(a.in_city == k) & (a.lived_in == 3)].extra * a[(a.in_city == k) & (a.lived_in == 3)].w).sum())) for n, k in [('city', True), ('uninc', False)]})
for L in 'ABCD':
    s = g[g.leads.str.contains(L)]
    st['by_lead'][L].update(add=int((s.luca_action == 'add').sum()), check=int((s.luca_action == 'check').sum()),
                            likely=int(s[(s.luca_action == 'add') & (s.lived_in >= 4)].extra.sum()), possible=int(s[(s.luca_action == 'add') & (s.lived_in == 3)].extra.sum()))
tier = lambda act, lv: 'likely' if act == 'add' and lv >= 4 else 'possible' if act == 'add' else act
g['t1'] = [tier(x, y or 0) for x, y in zip(g.action1, g.lived1)]; g['t2'] = [tier(x, y) for x, y in zip(g.luca_action, g.lived_in)]
st['moves'] = pd.crosstab(g.t1, g.t2).to_dict()
print(pd.crosstab(g.t1, g.t2, margins=True)); print('est', est, 'raw', est_raw, 'head', head, 'gone', st['gone'])
# image sheets for the shown set: NAIP+lidar 16 a sheet (sheets/s#.webp), county photo 8 a sheet (cvs/c#.webp)
show = sorted(p['key'] for p in PS if p['luca_action'] in ('add', 'check') or p['gone'] == 'yes')
pos = {k: i for i, k in enumerate(show)}
for d in ('sheets', 'cvs'):
    for f in os.listdir(f'{S}/{d}'): os.remove(f'{S}/{d}/{f}')
for s in range(0, len(show), 16):
    grp = show[s:s + 16]; Sh = Image.new('RGB', (1552, 512 * 16), 'white')
    for i, k in enumerate(grp): Sh.paste(Image.open(f'{R}/work/views/{k}.webp').convert('RGB'), (0, 512 * i))
    Sh.save(f'{S}/sheets/s{s // 16}.webp', quality=80, method=5)
for s in range(0, len(show), 8):
    grp = show[s:s + 8]; Sh = Image.new('RGB', (2048, 1024 * 4))
    for i, k in enumerate(grp): Sh.paste(Image.open(f'{R}/work/cviews/{k}.webp').crop((0, 0, 1024, 1024)), ((i % 2) * 1024, (i // 2) * 1024))
    Sh.save(f'{S}/cvs/c{s // 8}.webp', quality=76, method=5)
for p in PS:
    for f in ('sh', 'si', 'cs', 'ci'): p.pop(f, None)
    if p['key'] in pos:
        i = pos[p['key']]; p.update(sh=i // 16, si=i % 16, cs=i // 8, ci=i % 8)
json.dump(PS, open(S + '/data/parcels.json', 'w'), separators=(',', ':'))
json.dump({k: V[k] for k in show}, open(R + '/work/cands_shown.json', 'w'), separators=(',', ':'))
json.dump(st, open(S + '/data/stats.json', 'w'), indent=1)
print('shown', len(show), 'sheets', -(-len(show) // 16), 'cvs', -(-len(show) // 8))
