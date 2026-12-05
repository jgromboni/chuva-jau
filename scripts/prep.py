import numpy; numpy.in1d=numpy.isin
import numpy as np, rasterio, shapely, json, pyarrow.parquet as pq
from shapely.geometry import shape, mapping, box
from rasterio.features import rasterize, shapes
from scipy import ndimage as nd
from pysheds.grid import Grid
D='/home/user/jm/data/'; O='/home/user/jm/site/data/'
import os; os.makedirs(O,exist_ok=True)
wat=pq.read_table(D+'water.parquet').to_pylist()
for r in wat: r['g']=shapely.from_wkb(r['geometry']); r['n']=(r['names'] or {}).get('primary')
rj=[r['g'] for r in wat if r['n']=='Rio Jaú' and 'Line' in r['g'].geom_type]
with rasterio.open(D+'dem.tif') as s:
    a=s.read(1).astype('float32'); p=s.profile; T=s.transform
m=rasterize([(g,1) for g in rj],out_shape=a.shape,transform=T,all_touched=True).astype(bool)
a2=a-np.where(m,20,0)-np.where(nd.binary_dilation(m)&~m,5,0)
p.update(dtype='float32')
with rasterio.open(D+'burn.tif','w',**p) as o: o.write(a2,1)
g=Grid.from_raster(D+'burn.tif'); dem=g.read_raster(D+'burn.tif')
f=g.resolve_flats(g.fill_depressions(g.fill_pits(dem))); fd=g.flowdir(f); acc=g.accumulation(fd)
A=np.asarray(acc)
def poly(mask,simp):
    gs=[shape(gm) for gm,v in shapes(mask.astype('uint8'),mask=mask,transform=T) if v==1]
    return shapely.unary_union(gs).simplify(simp)
for name,(lon,lat) in {'centro':(-48.575,-22.288),'saida':(-48.60,-22.27)}.items():
    x,y=g.snap_to_mask(acc>20000,(lon,lat))
    C=np.asarray(g.catchment(x=x,y=y,fdir=fd,xytype='coordinate')).astype(bool)
    print(name,x,y,'km2',C.sum()*(30*30*0.927)/1e6, 'edge', C[0].any(),C[-1].any(),C[:,0].any(),C[:,-1].any())
    np.save(D+f'cat_{name}.npy',C)
# HAND on unburned DEM with burned flowdir
dem0=g.read_raster(D+'dem.tif'); hand=np.asarray(g.compute_hand(fd,g.fill_pits(dem0),acc>2000))
np.savez_compressed(D+'hydro.npz',acc=A,hand=hand)
