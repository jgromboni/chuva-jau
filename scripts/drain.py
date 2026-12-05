import numpy; numpy.in1d=numpy.isin
import numpy as np, json, shapely
from shapely.geometry import shape, mapping
from pysheds.grid import Grid
D='/home/user/jm/data/'; O='/home/user/jm/site/data/'
g=Grid.from_raster(D+'burn.tif'); dem=g.read_raster(D+'burn.tif')
f=g.resolve_flats(g.fill_depressions(g.fill_pits(dem))); fd=g.flowdir(f); acc=g.accumulation(fd)
A=np.asarray(acc); cell=30*30*0.927/1e6
net=g.extract_river_network(fd,acc>int(0.6/cell))
bac=shape(json.load(open(O+'bacia.json'))['features'][0]['geometry']).buffer(0.004)
T=g.affine; out=[]
for ft in net['features']:
    ln=shape(ft['geometry'])
    if not ln.intersects(bac): continue
    x,y=ln.coords[-1]; c,r=~T*(x,y); a=A[min(int(r),A.shape[0]-1),min(int(c),A.shape[1]-1)]*cell
    ln=ln.intersection(bac).simplify(0.00012)
    if ln.is_empty or ln.geom_type not in('LineString','MultiLineString'): continue
    k=1 if a>150 else 2 if a>15 else 3 if a>3 else 4
    out.append({'type':'Feature','properties':{'k':k,'a':round(float(a),1)},'geometry':mapping(shapely.set_precision(ln,1e-5))})
s=json.dumps({'type':'FeatureCollection','features':out},separators=(',',':')); open(O+'drenagem.json','w').write(s)
print(len(out),len(s)//1024,'KB')
