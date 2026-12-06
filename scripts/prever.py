"""Previsão do nível do Rio Jaú para as próximas 6 h. Lê data/cemaden.json e data/modelo.json,
busca a chuva da bacia no Open-Meteo (últimas 24 h e próximas 6 h) e grava data/previsao.json."""
import json, os, datetime, urllib.request, urllib.parse
import numpy as np
D = os.path.join(os.path.dirname(__file__), '..', 'data')
PTS = [[-48.509,-22.353],[-48.509,-22.302],[-48.415,-22.404],[-48.415,-22.353],[-48.415,-22.302],[-48.32,-22.404],[-48.32,-22.353]]
LEITO, K = 2.44, 1.0
mod = json.load(open(f'{D}/modelo.json')); cem = json.load(open(f'{D}/cemaden.json'))
rio = next(e for e in cem['estacoes'] if e['cod'].endswith('H'))
obs = [(datetime.datetime.fromisoformat(t.replace('Z', '+00:00')), v) for t, v in rio.get('nivel', [])]
pl = [e for e in cem['estacoes'] if e['cod'].endswith('A') and e.get('acc24hr') is not None]
def media(k): v = [e[k] for e in pl if e.get(k) is not None]; return float(np.mean(v)) if v else 0.0
q = {'latitude': ','.join(str(p[1]) for p in PTS), 'longitude': ','.join(str(p[0]) for p in PTS), 'hourly': 'precipitation',
     'past_days': 1, 'forecast_days': 2, 'timezone': 'GMT'}
r = json.loads(urllib.request.urlopen(urllib.request.Request('https://api.open-meteo.com/v1/forecast?' + urllib.parse.urlencode(q), headers={'User-Agent': 'chuva-jau/1.0'}), timeout=60).read())
L = r if isinstance(r, list) else [r]
tt = [datetime.datetime.fromisoformat(t + ':00+00:00') for t in L[0]['hourly']['time']]
bac = np.nanmean(np.array([[x['hourly']['precipitation'][i] or 0 for x in L] for i in range(len(tt))], dtype=float), axis=1)
out = {'gerado': datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%MZ'), 'leito': LEITO, 'k': K, 'obs': [], 'prev': [], 'chuva': []}
if obs:
    t0, n0 = obs[-1]
    def ate(h): return ([v for t, v in obs if t <= t0 - datetime.timedelta(hours=h)] or [n0])[-1]
    def bsum(a, b): return float(sum(v for t, v in zip(tt, bac) if t0 + datetime.timedelta(hours=a) < t <= t0 + datetime.timedelta(hours=b)))
    f = {'n0': n0, 'd1': n0 - ate(1), 'd3': n0 - ate(3), 'p1': media('acc1hr'), 'p3': media('acc3hr'), 'p6': media('acc6hr') or media('acc3hr'),
         'p12': media('acc12hr') or media('acc24hr') / 2, 'b3': bsum(-3, 0), 'b6': bsum(-6, 0), 'b12': bsum(-12, 0), 'b24': bsum(-24, 0)}
    for h in range(1, 7):
        hz = mod['horizontes'][str(h)]; f[f'f{h}'] = bsum(0, h)
        m = hz['coef'][0] + sum(c * f[k] for c, k in zip(hz['coef'][1:], hz['cols'])); e = hz['erro']
        m = max(m, 0.0)
        out['prev'].append([(t0 + datetime.timedelta(hours=h)).strftime('%Y-%m-%dT%H:%MZ'), round(m, 2), round(max(m - e, 0), 2), round(m + e, 2)])
    out['obs'] = [[t.strftime('%Y-%m-%dT%H:%MZ'), v] for t, v in obs if t >= t0 - datetime.timedelta(hours=26)]
    out['atributos'] = {k: round(v, 2) for k, v in f.items()}
json.dump(out, open(f'{D}/previsao.json', 'w'), separators=(',', ':'))
print('previsão', out['prev'])
