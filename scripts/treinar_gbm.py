"""Treina a previsão do Rio Jaú para 1 e 2 h (gradient boosting) e exporta as árvores em data/modelo_rio.json.
Uso: python scripts/treinar_gbm.py <pasta com hist/ e om/>   (precisa de scikit-learn só aqui)"""
import sys, os, json, warnings; warnings.filterwarnings('ignore')
import numpy as np, pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor as HGB
sys.path.insert(0, os.path.dirname(__file__))
from feicoes import F, feicoes, horaria_nivel, horaria_chuva, arvores_prever
sys.argv = [sys.argv[0], sys.argv[1] if len(sys.argv) > 1 else '.']
exec(open(os.path.join(os.path.dirname(__file__), 'treinar.py')).read().split("if __name__")[0])
H = sys.argv[1]
lv = OFFSET - serie('352530011H'); lv = lv[(lv > -0.5) & (lv < 8)]
nh = horaria_nivel(lv)
pl = pd.concat([horaria_chuva(serie(c)) for c in ('352530001A', '352530002A', '352530003A')], axis=1, sort=True).mean(axis=1)
e5, hf = om('era5'), om('hf'); bac = hf.combine_first(e5)
X = feicoes(nh, pl, bac)
EV = {'25/10/2026': ('2026-10-24 12:00', '2026-10-26 12:00'), '25/11/2026': ('2026-11-24 18:00', '2026-11-26 06:00'),
      '30/11/2026': ('2026-11-30 12:00', '2026-12-01 14:00'), '01/02/2017': ('2017-01-31 06:00', '2017-02-02 06:00'), '29/12/2022': ('2022-12-28 12:00', '2022-12-30 06:00')}
P = dict(max_iter=400, learning_rate=0.05, max_leaf_nodes=15, min_samples_leaf=10, random_state=0)
def exporta(m):
    arv = []
    for (pr,) in m._predictors:
        nd = pr.nodes
        arv.append({'f': nd['feature_idx'].tolist(), 't': [float(x) for x in nd['num_threshold']], 'l': nd['left'].tolist(), 'r': nd['right'].tolist(),
                    'folha': nd['is_leaf'].astype(int).tolist(), 'v': [float(x) for x in nd['value']], 'm': nd['missing_go_to_left'].astype(int).tolist()})
    return {'base': float(np.ravel(m._baseline_prediction)[0]), 'arvores': arv}
mod = {'atributos': F, 'offset': OFFSET, 'horizontes': {}, 'teste': {}}
for h in (1, 2):
    y = nh.shift(-h).reindex(X.index); D = X.assign(y=y).dropna(subset=['n0', 'y'])
    w = 1 + 4 * (D.n0 > 1) + 4 * (D.p6 > 10) + 8 * (D.y > 2)
    erros = []
    for nome, (a, b) in EV.items():
        A, B = pd.Timestamp(a, tz='UTC'), pd.Timestamp(b, tz='UTC')
        tr = (D.index < A - pd.Timedelta('2D')) | (D.index > B + pd.Timedelta('2D'))
        m = HGB(**P).fit(D.loc[tr, F], D.loc[tr, 'y'], sample_weight=w[tr])
        T = D.loc[a:b]; p = m.predict(T[F]); hi = (T.y > 1).values
        erros += list(np.abs(p[hi] - T.y.values[hi]))
        mod['teste'].setdefault(nome, {})[str(h)] = {'pico_real': round(float(T.y.max()), 2), 'pico_prev': round(float(p.max()), 2), 'erro_medio_rio_alto': round(float(np.mean(np.abs(p[hi] - T.y.values[hi]))), 2)}
    e80 = float(np.percentile(erros, 80))
    m = HGB(**P).fit(D[F], D['y'], sample_weight=w)
    ex = exporta(m)
    chk = np.abs(arvores_prever(ex, D[F].values[-300:]) - m.predict(D[F].iloc[-300:])).max()
    print(f'h={h}: faixa (80% dos erros com rio > 1 m) ±{e80:.2f} m; conferência da exportação {chk:.1e}')
    mod['horizontes'][str(h)] = {**ex, 'erro': round(e80, 2)}
print(json.dumps(mod['teste'], ensure_ascii=False))
json.dump(mod, open('data/modelo_rio.json', 'w'), separators=(',', ':'))
print(os.path.getsize('data/modelo_rio.json') / 1e6, 'MB')
