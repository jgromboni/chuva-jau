"""Previsão do nível do Rio Jaú para 1 e 2 h depois da última leitura da régua.
Lê data/cemaden.json e data/modelo_rio.json, busca a chuva da bacia no Open-Meteo e grava data/previsao.json."""
import json, os, sys, datetime, urllib.request, urllib.parse
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(__file__))
from feicoes import F, feicoes, horaria_nivel, arvores_prever
D = os.path.join(os.path.dirname(__file__), '..', 'data')
PTS = [[-48.509,-22.353],[-48.509,-22.302],[-48.415,-22.404],[-48.415,-22.353],[-48.415,-22.302],[-48.32,-22.404],[-48.32,-22.353]]
mod = json.load(open(f'{D}/modelo_rio.json')); cem = json.load(open(f'{D}/cemaden.json'))
agora = pd.Timestamp.now(tz='UTC')
rio = next(e for e in cem['estacoes'] if e['cod'].endswith('H'))
out = {'gerado': agora.strftime('%Y-%m-%dT%H:%MZ'), 'prev': [], 'valida': False}
niv = pd.Series({pd.Timestamp(t): v for t, v in rio.get('nivel', [])}, dtype=float).sort_index()
if len(niv) >= 4:
    nh = horaria_nivel(niv)
    idx = pd.date_range(nh.index[0] - pd.Timedelta('24h'), nh.index[-1], freq='1h')
    nh = nh.reindex(idx)
    # chuva dos pluviômetros: a chave é o início da hora; no treino o rótulo é o fim da hora
    ser = []
    for e in cem['estacoes']:
        if e['cod'].endswith('A') and e.get('chuva'):
            ser.append(pd.Series({pd.Timestamp(t) + pd.Timedelta('1h'): v for t, v in e['chuva']}, dtype=float))
    pl = pd.concat(ser, axis=1).mean(axis=1) if ser else pd.Series(dtype=float)
    try:
        q = {'latitude': ','.join(str(p[1]) for p in PTS), 'longitude': ','.join(str(p[0]) for p in PTS), 'hourly': 'precipitation',
             'past_days': 3, 'forecast_days': 1, 'timezone': 'GMT'}
        r = json.loads(urllib.request.urlopen(urllib.request.Request('https://api.open-meteo.com/v1/forecast?' + urllib.parse.urlencode(q), headers={'User-Agent': 'chuva-jau/1.0'}), timeout=60).read())
        L = r if isinstance(r, list) else [r]
        bac = pd.Series(np.nanmean(np.array([x['hourly']['precipitation'] for x in L], dtype=float), axis=0), index=pd.to_datetime(L[0]['hourly']['time'], utc=True))
    except Exception as e:
        print('open-meteo', type(e).__name__); bac = pd.Series(dtype=float)
    X = feicoes(nh, pl, bac)
    t0 = nh.last_valid_index(); x = X.loc[[t0], F].values
    n0 = float(nh[t0]); out.update(t0=t0.strftime('%Y-%m-%dT%H:%MZ'), n0=round(n0, 2), valida=bool(agora - t0 <= pd.Timedelta('3h')))
    for h in ('1', '2'):
        hz = mod['horizontes'][h]; m = max(0.0, float(arvores_prever(hz, x)[0])); e = max(0.1, hz['erro'] * min(1.0, max(m, n0) / 2.0))  # faixa medida com rio > 1 m; menor com rio baixo
        out['prev'].append([(t0 + pd.Timedelta(hours=int(h))).strftime('%Y-%m-%dT%H:%MZ'), round(m, 2), round(max(0.0, m - e), 2), round(m + e, 2)])
json.dump(out, open(f'{D}/previsao.json', 'w'), separators=(',', ':'))
print('previsão', out)
