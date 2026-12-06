"""Baixa o histórico (10 min) das estações do Cemaden em Jaú em janelas de ~15 dias.
Saída: hist/<estacao>_<ano>.csv.gz (datahora UTC; valor). Retoma de onde parou."""
import os, sys, time, gzip, datetime, urllib.request, urllib.parse
sys.path.insert(0, os.path.dirname(__file__))
from cemaden import token, BASE
EST = {'352530011H': '20', '352530001A': '10', '352530002A': '10', '352530003A': '10'}
OUT = sys.argv[1] if len(sys.argv) > 1 else 'hist'
os.makedirs(OUT, exist_ok=True)
tok = [token(), time.time()]
def get(q):
    if time.time() - tok[1] > 3 * 3600: tok[:] = [token(), time.time()]
    for tent in range(4):
        try:
            r = urllib.request.Request(f'{BASE}/pcds/dados_pcd?{urllib.parse.urlencode(q)}', headers={'token': tok[0], 'User-Agent': 'chuva-jau/1.0'})
            return urllib.request.urlopen(r, timeout=120).read().decode('utf-8', 'replace')
        except Exception as e:
            print('  erro', type(e).__name__, getattr(e, 'code', ''), 'tentativa', tent, flush=True); time.sleep(20 * (tent + 1))
    return ''
hoje = datetime.datetime.utcnow()
for cod, sen in EST.items():
    for ano in range(2014, hoje.year + 1):
        fn = f'{OUT}/{cod}_{ano}.csv.gz'
        if os.path.exists(fn) and ano < hoje.year: continue
        linhas = []
        d = datetime.datetime(ano, 1, 1)
        while d.year == ano and d < hoje:
            f = min(d + datetime.timedelta(days=15), datetime.datetime(ano + 1, 1, 1), hoje)
            txt = get({'rede': 11, 'codigo': cod, 'sensor': sen, 'inicio': d.strftime('%Y%m%d%H%M'), 'fim': f.strftime('%Y%m%d%H%M')})
            for ln in txt.splitlines():
                c = ln.split(';')
                if len(c) >= 10 and c[0] == cod: linhas.append(f'{c[6][:16]};{c[8]};{c[9]}')
            d = f; time.sleep(5.5)
        with gzip.open(fn, 'wt') as o: o.write('datahora_utc;valor;qualificacao\n' + '\n'.join(sorted(set(linhas))) + '\n')
        print(cod, ano, len(linhas), flush=True)
