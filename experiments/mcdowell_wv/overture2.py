import pyarrow.fs as fs, pyarrow.dataset as ds, pyarrow.compute as pc, pyarrow.parquet as pq, sys
s3=fs.S3FileSystem(anonymous=True, region='us-west-2')  # session-specific proxy and CA settings removed for publication
d=ds.dataset('overturemaps-us-west-2/release/2026-11-18.0/theme=buildings/type=building/', filesystem=s3, format='parquet')
F=lambda k: ds.field(('bbox',k))
flt=(F('xmin')>-81.995)&(F('xmax')<-81.300)&(F('ymin')>37.195)&(F('ymax')<37.552)
t=d.to_table(columns=['id','geometry','height','class','sources','bbox'], filter=flt)
pq.write_table(t, sys.argv[1]); print(t.num_rows)
