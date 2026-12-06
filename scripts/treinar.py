"""Treina a previsão do nível do Rio Jaú (1 a 6 h à frente).

Entradas (pasta do histórico):
  hist/352530011H_*.csv.gz  régua (sensor 20, distância; nível = OFFSET - valor)
  hist/3525300{01,02,03}A_*.csv.gz  pluviômetros (mm por leitura)
  om/era5.json, om/hf.json  chuva horária do Open-Meteo em 7 pontos da bacia
Saída: data/modelo.json com coeficientes por horizonte (regressão linear em atributos simples),
      lido pelo scripts/prever.py. Também imprime o desempenho nas cheias de 2026.
"""
import glob, gzip, json, os, sys
import numpy as np, pandas as pd

H = sys.argv[1] if len(sys.argv) > 1 else '.'
OUT = sys.argv[2] if len(sys.argv) > 2 else 'data/modelo.json'
OFFSET = 8.765


def serie(cod):
    fs = sorted(glob.glob(f'{H}/hist/{cod}_*.csv.gz'))
    df = pd.concat([pd.read_csv(f, sep=';', compression='gzip') for f in fs])
    df['t'] = pd.to_datetime(df['datahora_utc'], utc=True)
    ok = ('0000',) if cod.endswith('H') else ('0000', '0004')   # 0004 aparece em chuva forte real (30/11)
    df = df[df['qualificacao'].astype(str).str.zfill(4).isin(ok)]
    return df.set_index('t')['valor'].astype(float).sort_index()


def om(nome):
    p = f'{H}/om/{nome}.json'
    if not os.path.exists(p): return None
    d = json.load(open(p))
    s = pd.Series(np.nanmean(np.array(d['mm'], dtype=float), axis=1), index=pd.to_datetime(d['time'], utc=True))
    return s


def tabela():
    lv = OFFSET - serie('352530011H')
    lv = lv[(lv > -0.5) & (lv < 8)]
    nh = lv.resample('1h', label='right', closed='right').max()
    pl = [serie(c).resample('1h', label='right', closed='right').sum(min_count=1) for c in ('352530001A', '352530002A', '352530003A')]
    pl = pd.concat(pl, axis=1).mean(axis=1)
    e5, hf = om('era5'), om('hf')
    bac = e5.copy() if e5 is not None else pd.Series(dtype=float)
    if hf is not None: bac = hf.combine_first(bac)
    idx = nh.index
    X = pd.DataFrame(index=idx)
    X['n0'] = nh
    X['d1'] = nh - nh.shift(1)
    X['d3'] = nh - nh.shift(3)
    for k in (1, 3, 6, 12, 24):
        X[f'p{k}'] = pl.reindex(idx).rolling(k, min_periods=1).sum()
        X[f'b{k}'] = bac.reindex(idx).rolling(k, min_periods=1).sum()
    fut = bac.reindex(idx)
    for h in range(1, 7):
        X[f'f{h}'] = sum(fut.shift(-j) for j in range(1, h + 1))
        X[f'y{h}'] = nh.shift(-h)
    return X


ATR = ['n0', 'd1', 'd3', 'p1', 'p3', 'p6', 'p12', 'b3', 'b6', 'b12', 'b24']


def ajustar(X, h, ate):
    cols = ATR + [f'f{h}']
    D = X[cols + [f'y{h}']].dropna()
    D = D[D.index < ate]
    # pesa as horas com rio alto ou chuva, para o modelo não aprender só o rio parado
    w = 1 + 4 * (D['n0'] > 1.0) + 4 * (D['p6'] > 10) + 8 * (D[f'y{h}'] > 2.0)
    A = np.c_[np.ones(len(D)), D[cols].values]
    sw = np.sqrt(w.values)[:, None]
    lam = 1e-3 * np.eye(A.shape[1]); lam[0, 0] = 0
    coef = np.linalg.solve((A * sw).T @ (A * sw) + lam * len(D), (A * sw).T @ (D[f'y{h}'].values * sw[:, 0]))
    return cols, coef


def prever(X, cols, coef):
    return coef[0] + X[cols].values @ coef[1:]


if __name__ == '__main__':
    X = tabela()
    print('horas com régua:', X['n0'].notna().sum(), 'de', X.index.min(), 'a', X.index.max())
    print('picos acima de 2,4 m por ano:', (X['n0'] > 2.4).groupby(X.index.year).sum().to_dict())
    corte = pd.Timestamp('2025-07-01', tz='UTC')
    mod = {'offset': OFFSET, 'atributos': ATR, 'horizontes': {}}
    for h in range(1, 7):
        cols, c = ajustar(X, h, corte)
        T = X[cols + [f'y{h}']].dropna(); T = T[T.index >= corte]
        p = prever(T, cols, c); y = T[f'y{h}'].values
        alto = y > 2.0
        print(f'h={h}: erro médio {np.mean(np.abs(p - y)):.2f} m; com rio > 2 m: {np.mean(np.abs(p[alto] - y[alto])) if alto.any() else float("nan"):.2f} m ({alto.sum()} h)')
        err = float(np.percentile(np.abs(p[alto] - y[alto]), 80)) if alto.sum() > 5 else float(np.percentile(np.abs(p - y), 95))
        cols, c = ajustar(X, h, pd.Timestamp('2100-01-01', tz='UTC'))
        mod['horizontes'][str(h)] = {'cols': cols, 'coef': [round(float(v), 5) for v in c], 'erro': round(err, 2)}
    for ini, fim in (('2026-11-25 00:00', '2026-11-26 00:00'), ('2026-11-30 15:00', '2026-12-01 12:00')):
        T = X.loc[ini:fim]
        print('cheia', ini)
        for t, r in T.iterrows():
            ps = []
            for h in range(1, 7):
                hz = mod['horizontes'][str(h)]
                v = r[hz['cols']].values.astype(float)
                ps.append(hz['coef'][0] + float(np.dot(hz['coef'][1:], v)) if np.isfinite(v).all() else np.nan)
            print(t.strftime('%d %H'), f"{r['n0']:.2f}", ' '.join(f'{x:.2f}' for x in ps))
    json.dump(mod, open(OUT, 'w'), indent=1)
    # reconstituição da noite de 30/11: a cada hora, a previsão que o modelo teria feito (com a chuva que de fato caiu)
    lvl = (OFFSET - serie('352530011H')).loc['2026-11-30 12:00':'2026-12-01 14:00']
    pl = pd.concat([serie(c).resample('1h', label='right', closed='right').sum(min_count=1) for c in ('352530001A', '352530002A', '352530003A')], axis=1).mean(axis=1).loc['2026-11-30 12:00':'2026-12-01 14:00']
    passos = []
    for t, r in X.loc['2026-11-30 19:00':'2026-12-01 09:00'].iterrows():
        prev = []
        for h in range(1, 7):
            hz = mod['horizontes'][str(h)]; v = r[hz['cols']].values.astype(float)
            if not np.isfinite(v).all(): break
            m = hz['coef'][0] + float(np.dot(hz['coef'][1:], v)); e = hz['erro']
            prev.append([(t + pd.Timedelta(hours=h)).strftime('%Y-%m-%dT%H:%MZ'), round(m, 2), round(m - e, 2), round(m + e, 2)])
        passos.append({'t': t.strftime('%Y-%m-%dT%H:%MZ'), 'prev': prev})
    rep = {'obs': [[t.strftime('%Y-%m-%dT%H:%MZ'), round(float(v), 2)] for t, v in lvl.items()],
           'chuva': [[t.strftime('%Y-%m-%dT%H:%MZ'), round(float(v), 1)] for t, v in pl.dropna().items()], 'passos': passos}
    json.dump(rep, open(os.path.join(os.path.dirname(OUT), 'replay_3011.json'), 'w'), separators=(',', ':'))
