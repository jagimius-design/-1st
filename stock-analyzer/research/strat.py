from lab import *
Cm = C.loc[ME]
mom = Cm.shift(1) / Cm.shift(12) - 1          # 12-1 month momentum
sma = C.rolling(200).mean().loc[ME]
spy_up = (Cm["SPY"] > sma["SPY"])
vol = (C.pct_change().rolling(63).std() * np.sqrt(252)).loc[ME]

def topn(n, trend=False, regime=False, invvol=False, safe=None, look=mom):
    W = pd.DataFrame(0.0, index=ME, columns=C.columns)
    for d in ME:
        m = look.loc[d, STK].dropna()
        if trend: m = m[Cm.loc[d, m.index] > sma.loc[d, m.index]]
        if regime and not spy_up.loc[d]: m = m.iloc[:0]
        pick = m.nlargest(n).index
        if len(pick):
            w = (1 / vol.loc[d, pick]) if invvol else pd.Series(1.0, index=pick)
            W.loc[d, pick] = (w / w.sum()).values * (len(pick) / n if trend else 1)
        rest = 1 - W.loc[d].sum()
        if safe and rest > 1e-9: W.loc[d, safe] = rest
    return hold_monthly(W)

