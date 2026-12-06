import sys,warnings;warnings.filterwarnings('ignore');sys.argv=['x','/home/user/jm/hist']
exec(open('scripts/treinar.py').read().split("if __name__")[0])
import numpy as np,pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor as HGB
X=tabela()
pl=X['p1'].fillna(0)
for k in (2,4,8): X[f'p{k}']=pl.rolling(k,min_periods=1).sum()
X['pmax3']=pl.rolling(3,min_periods=1).max()
X['nmax6']=X['n0'].rolling(6,min_periods=1).max()
X['p2_4']=pl.shift(2).rolling(3,min_periods=1).sum();X['p4_8']=pl.shift(4).rolling(5,min_periods=1).sum()
F=['n0','d1','d3','nmax6','p1','p2','p3','p4','p6','p8','p12','p24','pmax3','p2_4','p4_8','b3','b6','b12','b24']
ev={'25/11':('2026-11-24 18:00','2026-11-26 06:00'),'30/11':('2026-11-30 12:00','2026-12-01 14:00'),'25/10':('2026-10-24 12:00','2026-10-26 12:00')}
for h in (1,2,3,4,6):
    y=X['n0'].shift(-h);D=X[F].assign(y=y).dropna(subset=['n0','y'])
    w=1+4*(D.n0>1)+4*(D.p6>10)+8*(D.y>2)
    for nome,(a,b) in ev.items():
        A,B=pd.Timestamp(a,tz='UTC'),pd.Timestamp(b,tz='UTC')
        tr=(D.index<A-pd.Timedelta('2D'))|(D.index>B+pd.Timedelta('2D'))
        m=HGB(max_iter=400,learning_rate=0.05,max_leaf_nodes=15,min_samples_leaf=10).fit(D.loc[tr,F],D.loc[tr,'y'],sample_weight=w[tr])
        T=D.loc[a:b];p=m.predict(T[F]);hi=(T.y>2).values
        # quando o modelo, olhando h horas antes, já dizia que o rio passaria de 2,44 m
        tpk=T.y.idxmax()
        print(f'h={h} {nome}: erro rio>2m {np.mean(np.abs(p[hi]-T.y.values[hi])):.2f} m; pico real {T.y.max():.2f} previsto {p.max():.2f}; 1o aviso >2,44: {T.index[p>2.44][0] if (p>2.44).any() else "-"} (real {T.index[T.y>2.44][0] if (T.y>2.44).any() else "-"})')
