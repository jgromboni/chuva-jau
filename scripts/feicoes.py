"""Atributos da previsão do nível do Rio Jaú, iguais no treino (histórico) e na previsão ao vivo.
nh: nível máximo por hora (rótulo no fim da hora); pl: chuva média dos pluviômetros de Jaú por hora; bac: chuva média da bacia (Open-Meteo)."""
import numpy as np, pandas as pd
F = ['n0', 'd1', 'd3', 'nmax6', 'p1', 'p2', 'p3', 'p4', 'p6', 'p8', 'p12', 'p24', 'pmax3', 'p2_4', 'p4_8', 'b3', 'b6', 'b12', 'b24']

def feicoes(nh, pl, bac):
    idx = nh.index
    pl = pl.reindex(idx).fillna(0); bac = bac.reindex(idx).fillna(0)
    X = pd.DataFrame(index=idx)
    X['n0'] = nh; X['d1'] = nh - nh.shift(1); X['d3'] = nh - nh.shift(3)
    X['nmax6'] = nh.rolling(6, min_periods=1).max()
    for k in (1, 2, 3, 4, 6, 8, 12, 24): X[f'p{k}'] = pl.rolling(k, min_periods=1).sum()
    X['pmax3'] = pl.rolling(3, min_periods=1).max()
    X['p2_4'] = pl.shift(2).rolling(3, min_periods=1).sum(); X['p4_8'] = pl.shift(4).rolling(5, min_periods=1).sum()
    for k in (3, 6, 12, 24): X[f'b{k}'] = bac.rolling(k, min_periods=1).sum()
    return X[F]

def horaria_nivel(s):  # série de leituras -> máximo por hora
    return s.resample('1h', label='right', closed='right').max()

def horaria_chuva(s):
    return s.resample('1h', label='right', closed='right').sum(min_count=1)

def arvores_prever(mod, X):
    """Soma das árvores exportadas do HistGradientBoosting (sem precisar do scikit-learn)."""
    A = np.asarray(X, dtype=float); out = np.full(len(A), mod['base'])
    for t in mod['arvores']:
        feat, thr, left, right, leaf, val, miss = (np.array(t[k]) for k in ('f', 't', 'l', 'r', 'folha', 'v', 'm'))
        for i, row in enumerate(A):
            n = 0
            while not leaf[n]:
                x = row[feat[n]]
                n = left[n] if (np.isnan(x) and miss[n]) or (not np.isnan(x) and x <= thr[n]) else right[n]
            out[i] += val[n]
    return out
