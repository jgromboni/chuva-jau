import numpy as np, rasterio, shapely, json, pyarrow.parquet as pq
from shapely.geometry import shape, mapping, box, Point
from rasterio.features import shapes
from PIL import Image
D='/home/user/jm/data/'; O='/home/user/jm/site/data/'
with rasterio.open(D+'dem.tif') as s: dem=s.read(1).astype('float32'); T=s.transform; B=s.bounds
H=np.load(D+'hydro.npz'); hand=H['hand']; C=np.load(D+'cat_saida.npy')
def r5(geom,nd=5):
    return shapely.set_precision(geom,10**-nd)
def fc(feats): return {'type':'FeatureCollection','features':feats}
def save(n,obj):
    s=json.dumps(obj,separators=(',',':'),ensure_ascii=False); open(O+n,'w').write(s); print(n,len(s)//1024,'KB')
def poly(mask,simp):
    gs=[shape(gm) for gm,v in shapes(mask.astype('uint8'),mask=mask,transform=T) if v==1]
    return shapely.unary_union(gs).buffer(0).simplify(simp)
bac=poly(C,0.0006); bac=max(bac.geoms,key=lambda g:g.area) if bac.geom_type=='MultiPolygon' else bac
bac=shapely.Polygon(bac.exterior)
save('bacia.json',fc([{'type':'Feature','properties':{'km2':423},'geometry':mapping(r5(bac))}]))
city=box(-48.625,-22.335,-48.515,-22.245)
# fundo de vale HAND<3 m, dentro da bacia, recorte cidade
mk=(hand<3)&C
hp=poly(mk,0.00025).intersection(city)
hp=shapely.MultiPolygon([g for g in getattr(hp,'geoms',[hp]) if g.geom_type=='Polygon' and g.area>2e-7])
save('fundo_vale.json',fc([{'type':'Feature','properties':{},'geometry':mapping(r5(hp))}]))
# rios
wat=pq.read_table(D+'water.parquet').to_pylist(); fr=[]; bb=bac.buffer(0.01)
for r in wat:
    g=shapely.from_wkb(r['geometry'])
    if r['subtype'] not in('river','stream','canal') or 'Line' not in g.geom_type or not g.intersects(bb): continue
    g=g.intersection(bb).simplify(0.0001)
    if g.is_empty or g.geom_type not in ('LineString','MultiLineString'): continue
    n=(r['names'] or {}).get('primary')
    fr.append({'type':'Feature','properties':{'n':n or '','k':1 if n=='Rio Jaú' else (2 if r['subtype']=='river' or (n and 'Ribeir' in n) else 3)},'geometry':mapping(r5(g))})
save('rios.json',fc(fr))
# ruas
seg=pq.read_table(D+'segment.parquet').to_pylist(); fs=[]
rank={'motorway':1,'trunk':1,'primary':2,'secondary':2,'tertiary':3,'residential':4,'unclassified':4,'living_street':4}
big=box(-48.80,-22.60,-48.20,-22.10)
for r in seg:
    k=rank.get(r['class']); 
    if not k: continue
    g=shapely.from_wkb(r['geometry'])
    if k>2 and not g.intersects(city): continue
    if k<=2 and not g.intersects(bac.buffer(0.03)): continue
    gg=g.simplify(0.00003)
    if gg.is_empty or len(gg.coords)<2: continue
    fs.append({'type':'Feature','properties':{'k':k},'geometry':mapping(r5(g.simplify(0.00003)))})
save('ruas.json',fc(fs))
# municipio
d=[x for x in pq.read_table(D+'division_area.parquet').to_pylist() if (x['names'] or {}).get('primary')=='Jaú']
mun=shapely.from_wkb(d[0]['geometry']).simplify(0.0005)
save('municipio.json',fc([{'type':'Feature','properties':{},'geometry':mapping(r5(mun))}]))
# areas de risco (plano de contingencia 2024) - posicao aproximada pelo nome da rua
risk=[('Jaú-01','R3','Quintino Bocaiúva',['Rua Quintino Bocaiúva','Rua Quintino Bocaiuva']),
 ('Jaú-02','R2','Sempre Verde',['Alameda Lourenço Avelino']),
 ('Jaú-03','R2','Paineiras',['Avenida Prefeito Luiz Liarte']),
 ('Jaú-04','R2','Jd. Santo Antônio',['Avenida Francisco Canhos']),
 ('Jaú-05','R2','Jd. São José',[]),
 ('Jaú-06','R2','Av. do Café',['Avenida do Café','Avenida Joaquim Ferraz de Camargo'])]
fk=[]
for cod,cl,nm,streets in risk:
    gs=[shapely.from_wkb(r['geometry']) for r in seg if (r['names'] or {}).get('primary') in streets]
    gs=[g for g in gs if g.intersects(city)]
    if gs:
        u=shapely.unary_union(gs); 
        # ponto da rua mais baixo em HAND (mais perto do fundo de vale)
        pts=[u.interpolate(t,normalized=True) for t in np.linspace(0,1,40)]
        def hv(p):
            row,col=rasterio.transform.rowcol(T,p.x,p.y); return hand[row,col]
        p=min(pts,key=hv)
    else: p=Point(-48.5745,-22.2785)  # Campo Municipal / Jd São José
    fk.append({'type':'Feature','properties':{'cod':cod,'cl':cl,'n':nm},'geometry':mapping(r5(p))})
    print(cod,p)
save('risco.json',fc(fk))
# pluviometros CEMADEN (posicao aproximada pelos locais citados no plano)
pl=[('Novo Horizonte','EMEF Helena Pirágine',-48.54526,-22.26672),('Sanzovo','EMEF Alvarina B. Souza',-48.58049,-22.29461),
    ('Paineiras','Captação Saemja',-48.5460,-22.3031),('Figueira','Fatec Jahu',-48.54866,-22.31528)]
save('pluviometros.json',fc([{'type':'Feature','properties':{'n':a,'local':b},'geometry':{'type':'Point','coordinates':[x,y]}} for a,b,x,y in pl]))
# hillshade
dx=30*0.927; dy=30
gy,gx=np.gradient(dem,dy,dx)
sl=np.arctan(np.hypot(gx,gy)*2.5); asp=np.arctan2(-gx,gy)
az=np.radians(315); alt=np.radians(45)
hs=np.sin(alt)*np.cos(sl)+np.cos(alt)*np.sin(sl)*np.cos(az-asp)
hs=np.clip(hs,0,1)
shade=np.clip((0.78-hs)/0.78,0,1)  # escurece encostas sombreadas
img=np.zeros(dem.shape+(4,),'uint8'); img[...,:3]=40; img[...,3]=(shade**1.3*150).astype('uint8')
Image.fromarray(img).resize((1080,900),Image.LANCZOS).save(O+'relevo.png',optimize=True)
json.dump({'bounds':[B.left,B.bottom,B.right,B.top]},open(O+'relevo.json','w'))
print(B)
