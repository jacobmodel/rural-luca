import duckdb, sys
out=sys.argv[1]
con=duckdb.connect()
con.execute("INSTALL httpfs; LOAD httpfs; INSTALL spatial; LOAD spatial;")
# session-specific proxy and CA settings removed for publication
con.execute("SET s3_region='us-west-2';")
con.execute("CREATE SECRET (TYPE s3, PROVIDER config, REGION 'us-west-2', KEY_ID '', SECRET '');")
q=f"""
COPY (
 SELECT id, height, num_floors, class, subtype,
        sources[1].dataset AS src, ST_AsWKB(geometry) AS geometry
 FROM read_parquet('s3://overturemaps-us-west-2/release/2026-11-18.0/theme=buildings/type=building/*', hive_partitioning=1)
 WHERE bbox.xmin > -81.995 AND bbox.xmax < -81.300 AND bbox.ymin > 37.195 AND bbox.ymax < 37.552
) TO '{out}' (FORMAT parquet);
"""
con.execute(q); print(con.execute(f"select count(*), src from read_parquet('{out}') group by src").fetchall())
