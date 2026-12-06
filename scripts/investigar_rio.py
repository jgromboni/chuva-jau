"""Uso manual: baixa sensores da estação hidrológica do Rio Jaú (20/11 a hoje) e o catálogo de sensores."""
import json, os, urllib.parse, datetime, sys
sys.path.insert(0, os.path.dirname(__file__))
from cemaden import req, token, BASE
H = {'token': token()}; out = {}
try: out['catalogo'] = req(f'{BASE}/pcds-tipo-estacao/sensores?tipoestacao=3', headers=H)
except Exception as e: out['catalogo_erro'] = f'{type(e).__name__} {getattr(e, "code", "")}'
fim = datetime.datetime.utcnow().strftime('%Y%m%d%H%M')
for s in ('20', '260', '270'):
    q = urllib.parse.urlencode({'rede': 11, 'codigo': '352530011H', 'sensor': s, 'inicio': '202611200000', 'fim': fim})
    h = {**H, 'Accept': 'text/csv'}
    import urllib.request
    try:
        with urllib.request.urlopen(urllib.request.Request(f'{BASE}/pcds/dados_pcd?{q}', headers={'User-Agent': 'chuva-jau/1.0', **h}), timeout=60) as r:
            out[s] = r.read().decode('utf-8', 'replace')
    except Exception as e: out[s] = f'erro {type(e).__name__} {getattr(e, "code", "")}'
json.dump(out, open(os.path.join(os.path.dirname(__file__), '..', 'data', 'rio_jau_investigacao.json'), 'w'), ensure_ascii=False, indent=1)
print({k: len(v) for k, v in out.items()})
