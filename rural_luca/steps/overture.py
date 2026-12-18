"""Overture Maps: the county outline (divisions), then buildings, addresses (USDOT NAD in the US) and road segments
inside the download box, read straight from the public S3 release with pyarrow (row groups filtered on bbox).
If the config has no bbox, it is the county outline's bounds padded by bbox_pad_deg (saved to county_bbox.json).
out: D/counties.parquet, D/county_bbox.json, D/buildings.parquet, D/addresses.parquet, D/segments.parquet
"""
import json

from .. import geo
from ..config import resolve_late
from ..remote import s3fs

THEMES = [('buildings', 'theme=buildings/type=building/', ['id', 'geometry', 'sources', 'subtype', 'class', 'height']),
          ('addresses', 'theme=addresses/type=address/', None),
          ('segments', 'theme=transportation/type=segment/', ['id', 'geometry', 'subtype', 'class'])]


def run(C):
    import pyarrow.dataset as ds, pyarrow.parquet as pq
    O = C.overture; fs = s3fs(O.s3_region); root = f'{O.bucket}/release/{O.release}/'
    F = lambda k: ds.field(('bbox', k))
    inside = lambda x0, y0, x1, y1: (F('xmin') > x0) & (F('xmax') < x1) & (F('ymin') > y0) & (F('ymax') < y1)
    dd = ds.dataset(root + 'theme=divisions/type=division_area/', filesystem=fs, format='parquet')
    t = dd.to_table(columns=['id', 'names', 'subtype', 'region', 'geometry'],
                    filter=inside(*C.county_search_bbox) & (ds.field('subtype') == 'county') & (ds.field('region') == C.overture_region))
    pq.write_table(t, C.d('counties.parquet')); print('counties', t.num_rows)
    if C.bbox is None:
        k = geo.gdf_wkb(t.to_pandas(), columns=['names']); k = k[[n['primary'] == C.county_name for n in k.names]]
        assert len(k), f'{C.county_name} not found in Overture divisions'
        C.bbox = geo.pad_bbox([float(v) for v in k.total_bounds], C.bbox_pad_deg)
    json.dump(C.bbox, open(C.d('county_bbox.json'), 'w')); resolve_late(C)
    print('download box', C.bbox)
    for name, path, cols in THEMES:
        t = ds.dataset(root + path, filesystem=fs, format='parquet').to_table(columns=cols, filter=inside(*C.bbox))
        pq.write_table(t, C.d(f'{name}.parquet')); print(name, t.num_rows, flush=True)
