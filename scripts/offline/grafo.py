# Grafo de ruas para a gota correr pela sarjeta: nós a cada ~25 m com cota do DTM preenchido
import numpy; numpy.in1d=numpy.isin
import numpy as np, rasterio, shapely, json, pyarrow.parquet as pq
from shapely.ops import unary_union
from pysheds.grid import Grid
D='/home/user/jm/data/'
with rasterio.open(D+'dem.tif') as s: Z=s.read(1).astype('float64'); T=s.transform; prof=s.profile
with rasterio.open(D+'burn.tif') as s: B=s.read(1).astype('float64')
with rasterio.open(D+'dtm.tif') as s: Dt=s.read(1).astype('float64')
dtmb=Dt-(Z-B)                       # DTM com o leito do rio gravado
p=prof.copy(); p.update(dtype='float64')
with rasterio.open('/tmp/dtmb.tif','w',**p) as o: o.write(dtmb,1)
g=Grid.from_raster('/tmp/dtmb.tif'); d=g.read_raster('/tmp/dtmb.tif')
fz=np.asarray(g.resolve_flats(g.fill_depressions(g.fill_pits(d))))
acc=np.load(D+'flow.npz')['acc']
BB=(-48.625,-22.335,-48.50,-22.245)
OK={'residential','unclassified','tertiary','secondary','primary','trunk','living_street','unknown','pedestrian'}
rows=pq.read_table(D+'segment.parquet',columns=['geometry','names','class','subtype']).to_pylist()
box=shapely.box(*BB); L=[];NM=[]
for r in rows:
    if r['subtype']!='road' or r['class'] not in OK: continue
    gm=shapely.from_wkb(r['geometry'])
    if not gm.intersects(box): continue
    nm=(r['names'] or {}).get('primary') or ''
    L.append(gm); NM.append(nm)
print(len(L),'segmentos')
# noda nas interseções preservando o nome: une e depois recupera o nome pelo segmento original mais próximo
U=unary_union(L)
tree=shapely.STRtree(L)
nodes={}; xy=[]; E=[]; names=[]; nidx={}
def nid(x,y):
    k=(round(x,6),round(y,6))
    if k not in nodes: nodes[k]=len(xy); xy.append(k)
    return nodes[k]
for ln in shapely.get_parts(U):
    if ln.length<1e-6: continue
    mid=ln.interpolate(0.5,normalized=True)
    j=tree.query_nearest(mid)[0]; nm=NM[j]
    if nm not in nidx: nidx[nm]=len(names); names.append(nm)
    mlen=ln.length*105000
    n=max(1,int(round(mlen/25)))
    pts=[ln.interpolate(i/n,normalized=True) for i in range(n+1)]
    ids=[nid(p.x,p.y) for p in pts]
    for a,b in zip(ids,ids[1:]):
        if a!=b: E.append((a,b,nidx[nm]))
xy=np.array(xy); print(len(xy),'nós',len(E),'arestas')
cc,rr=~T*(xy[:,0],xy[:,1]); rr=rr.astype(int); cc=cc.astype(int)
# cota: bilinear simples no DTM preenchido
zf=fz[rr,cc]; za=acc[rr,cc]
out={'n':[[int(round((x-BB[0])*1e5)),int(round((y-BB[1])*1e5)),int(round(z*10))] for (x,y),z in zip(xy,zf)],
     'x0':BB[0],'y0':BB[1],'e':[list(e) for e in E],'nomes':names}
json.dump(out,open('/home/user/chuva-jau/data/mapa/sarjeta.json','w'),separators=(',',':'))
import os;print(os.path.getsize('/home/user/chuva-jau/data/mapa/sarjeta.json')/1e6,'MB')
# --- saídas por terreno livre: de cada ponto baixo da rua, até um nó mais baixo sem cruzar construção ---
from scipy.spatial import cKDTree
z=np.array([v[2] for v in out['n']]); nn=len(z)
nb=[set() for _ in range(nn)]
for a,b,k in E: nb[a].add(b); nb[b].add(a)
P=np.c_[xy[:,0]*102800,xy[:,1]*110540]; KD=cKDTree(P)
bl=[shapely.from_wkb(r['geometry']) for r in pq.read_table(D+'building.parquet',columns=['geometry']).to_pylist()]
BT=shapely.STRtree(bl)
livre=[]
for i in range(nn):
    if any(z[j]<z[i] for j in nb[i]): continue      # ainda tem descida pela rua
    best=None;bs=0
    for j in KD.query_ball_point(P[i],150):
        if j==i or j in nb[i] or z[j]>z[i]-3: continue
        dist=np.hypot(*(P[j]-P[i]));
        if dist<15: continue
        sc=(z[i]-z[j])/dist
        if sc<=bs: continue
        ln=shapely.LineString([xy[i],xy[j]])
        if len(BT.query(ln.buffer(4/105000),predicate='intersects')): continue
        best,bs=j,sc
    if best is not None: livre.append([i,int(best)])
out['l']=livre
print(sum(1 for i in range(nn) if not any(z[j]<z[i] for j in nb[i])),'pontos baixos;',len(livre),'com saída livre')
json.dump(out,open('/home/user/chuva-jau/data/mapa/sarjeta.json','w'),separators=(',',':'))
