# Step 1. Overture Maps: county polygon (divisions), buildings, addresses (USDOT NAD in the US) and road segments
# inside the config bbox, read straight from the public S3 release with pyarrow.
# out: D/counties.parquet, D/buildings.parquet, D/addresses.parquet, D/segments.parquet
import pyarrow.dataset as ds, pyarrow.parquet as pq
from rlconfig import load, d, s3fs
C = load(); O = C.overture
s3 = s3fs(O.s3_region)
R = f'{O.bucket}/release/{O.release}/'
F = lambda k: ds.field(('bbox', k))
bb = lambda x0, y0, x1, y1: (F('xmin') > x0) & (F('xmax') < x1) & (F('ymin') > y0) & (F('ymax') < y1)
box = tuple(C.bbox)
dd = ds.dataset(R + 'theme=divisions/type=division_area/', filesystem=s3, format='parquet')
t = dd.to_table(columns=['id', 'names', 'subtype', 'region', 'geometry'],
                filter=bb(*C.county_search_bbox) & (ds.field('subtype') == 'county') & (ds.field('region') == C.overture_region))
pq.write_table(t, d(C, 'counties.parquet')); print('counties', t.num_rows)
dd = ds.dataset(R + 'theme=buildings/type=building/', filesystem=s3, format='parquet')
t = dd.to_table(columns=['id', 'geometry', 'sources', 'subtype', 'class', 'height'], filter=bb(*box))
pq.write_table(t, d(C, 'buildings.parquet')); print('buildings', t.num_rows)
dd = ds.dataset(R + 'theme=addresses/type=address/', filesystem=s3, format='parquet')
t = dd.to_table(filter=bb(*box)); pq.write_table(t, d(C, 'addresses.parquet')); print('addresses', t.num_rows, t.schema.names)
dd = ds.dataset(R + 'theme=transportation/type=segment/', filesystem=s3, format='parquet')
t = dd.to_table(columns=['id', 'geometry', 'subtype', 'class'], filter=bb(*box))
pq.write_table(t, d(C, 'segments.parquet')); print('segments', t.num_rows)
