import rasterio, numpy as np
from rasterio.windows import from_bounds
src='/vsicurl/https://copernicus-dem-30m.s3.amazonaws.com/Copernicus_DSM_COG_10_S23_00_W049_00_DEM/Copernicus_DSM_COG_10_S23_00_W049_00_DEM.tif'
with rasterio.open(src) as s:
    win=from_bounds(-48.80,-22.60,-48.20,-22.10,s.transform)
    a=s.read(1,window=win); T=s.window_transform(win); p=s.profile
p.update(width=a.shape[1],height=a.shape[0],transform=T,driver='GTiff',tiled=False,compress='deflate')
p={k:v for k,v in p.items() if k not in('blockxsize','blockysize')}
with rasterio.open('/home/user/jm/data/dem.tif','w',**p) as o: o.write(a,1)
print(a.shape,a.min(),a.max())
