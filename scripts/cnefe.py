"""Converte o CNEFE 2022 (IBGE) de Jaú em data/mapa/enderecos.json: {rua: [[número, lon, lat], ...]}."""
import csv, io, json, sys, zipfile, unicodedata, collections
z = zipfile.ZipFile(sys.argv[1]); nome = [n for n in z.namelist() if n.lower().endswith('.csv')][0]
raw = z.read(nome)
txt = raw.decode('utf-8') if raw[:3] != b'\xef\xbb\xbf' else raw[3:].decode('utf-8')
try: txt.encode('latin-1'); 
except Exception: pass
rd = csv.DictReader(io.StringIO(txt), delimiter=';')
print('colunas:', rd.fieldnames)
def col(*ks):
    for k in ks:
        for f in rd.fieldnames:
            if f.upper() == k: return f
F = {'tipo': col('NOM_TIPO_SEGLOGR'), 'tit': col('NOM_TITULO_SEGLOGR'), 'nome': col('NOM_SEGLOGR'), 'num': col('NUM_ENDERECO'),
     'lat': col('LATITUDE'), 'lon': col('LONGITUDE'), 'mun': col('COD_MUNICIPIO')}
print(F)
R = collections.defaultdict(dict)
for r in rd:
    if F['mun'] and not str(r[F['mun']]).startswith('3525300'): continue
    try: n = int(float(r[F['num']])); la = float(r[F['lat']].replace(',', '.')); lo = float(r[F['lon']].replace(',', '.'))
    except Exception: continue
    if n <= 0: continue
    rua = ' '.join(x for x in (r.get(F['tipo']) or '', r.get(F['tit']) or '', r.get(F['nome']) or '') if x).strip().upper()
    R[rua].setdefault(n, (round(lo, 5), round(la, 5)))
out = {k: sorted([n, *v] for n, v in d.items()) for k, d in R.items()}
json.dump(out, open(sys.argv[2], 'w'), separators=(',', ':'), ensure_ascii=False)
print(len(out), 'ruas', sum(len(v) for v in out.values()), 'endereços')
