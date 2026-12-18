"""AI-check sets: key lists, batches, panels and the rendered instructions an AI agent follows.

Each set lives in W/aicheck/: keys file, batch files (one checker per batch), panels/ (or adds_panels/), and a
PROMPT_<set>.md rendered from prompts/<template>.md. The checker writes one calls file per batch; the next step merges
them. See prompts/README.md for the sets and their output columns.
"""
import glob, os, re


class NeedsCalls(Exception):
    """A step wrote a set for the AI checker and needs its calls before it can go on (the pipeline stops here)."""


def write_batches(C, K, n, name, seed=None):
    """Split key table K into n batches (every n-th row, after an optional shuffle) -> W/aicheck/<name>_<i>.csv."""
    if seed is not None: K = K.sample(frac=1, random_state=seed).reset_index(drop=True)
    for i in range(n): K.iloc[i::n].to_csv(C.w('aicheck', f'{name}_{i}.csv'), index=False)
    print(name, n, 'batches of', [len(K.iloc[i::n]) for i in range(n)])


def calls(C, pattern, single):
    """Merge the calls files of one set: W/aicheck/<pattern> (numbered batches) or, if there are none, <single>.
    All columns are text; None if there are no calls yet."""
    import pandas as pd
    fs = sorted(glob.glob(C.w('aicheck', pattern))) or [C.w('aicheck', single)]
    fs = [f for f in fs if os.path.exists(f)]
    return pd.concat([pd.read_csv(f, dtype=str, keep_default_na=False) for f in fs]) if fs else None


def ortho_year(C):
    """Flight year of most ortho tiles in the county (from the tile URLs), e.g. '2023'."""
    try:
        import pyogrio
        u = pyogrio.read_dataframe(C.d('meta', 'ortho_index.gpkg'), columns=['aws_url'], read_geometry=False).aws_url
        return u.str.extract(r'_(\d{4})_Season')[0].mode().iloc[0]
    except Exception:
        return 'the flight year'


def render(C, template, name, **extra):
    """prompts/<template>.md with {{placeholders}} filled -> W/aicheck/PROMPT_<name>.md."""
    t = open(C.repo('prompts', f'{template}.md')).read()
    v = dict(county=C.county_name, state=C.state_name, title=C.title, work=C.w(), aicheck=C.w('aicheck'),
             naip_year=str(C.naip.year), ortho_year=ortho_year(C), **{k: str(x) for k, x in extra.items()})
    t = re.sub(r'\{\{(\w+)\}\}', lambda m: v.get(m.group(1), m.group(0)), t)
    p = C.w('aicheck', f'PROMPT_{name}.md'); open(p, 'w').write(t)
    return p
