import pyarrow.dataset as ds, pyarrow.fs as fs, pyarrow.parquet as pq, pyarrow.compute as pc, sys
s3=fs.S3FileSystem(anonymous=True,region='us-west-2')
W,S,E,N=-48.80,-22.60,-48.20,-22.10
for theme,typ in [('base','water'),('transportation','segment'),('places','place'),('divisions','division_area')]:
    d=ds.dataset(f'overturemaps-us-west-2/release/2026-11-18.0/theme={theme}/type={typ}/',filesystem=s3,format='parquet')
    F=lambda k: pc.field(('bbox',k))
    f=(F('xmin')<E)&(F('xmax')>W)&(F('ymin')<N)&(F('ymax')>S)
    cols=[c for c in ['id','geometry','names','class','subtype','categories','admin_level'] if c in d.schema.names]
    t=d.to_table(filter=f,columns=cols)
    pq.write_table(t,f'/home/user/jm/data/{typ}.parquet'); print(typ,t.num_rows,flush=True)
