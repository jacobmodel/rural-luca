"""Read the calls CSVs tolerantly: fields after the 9th are rejoined into the note (agents sometimes forget quotes)."""
import csv, glob, pandas as pd
COLS = ['key', 'dwellings', 'known', 'extra', 'extra_type', 'lived_in', 'luca_action', 'gone', 'confidence', 'note']
def read(pattern):
    rows = []
    for f in sorted(glob.glob(pattern)):
        for r in list(csv.reader(open(f)))[1:]:
            if not r or not r[0].startswith('P'): continue
            rows.append(r[:9] + [','.join(r[9:])])
    c = pd.DataFrame(rows, columns=COLS).drop_duplicates('key', keep='last')
    for k in ['dwellings', 'known', 'extra', 'lived_in']: c[k] = pd.to_numeric(c[k], errors='coerce')
    for k in ['extra_type', 'luca_action', 'gone', 'confidence']: c[k] = c[k].str.strip().str.lower()
    return c
