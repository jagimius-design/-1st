from lab import *
rows = []
rows.append(("B: SPY buy and hold", run(pd.DataFrame({"SPY": 1.0}, index=C.index))))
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

for n in (5, 10, 20):
    rows.append((f"v2: top {n} momentum", run(topn(n))))
rows.append(("v3: top 10 mom, above 200d", run(topn(10, trend=True))))
rows.append(("v3r: top 10 mom, above 200d + SPY regime", run(topn(10, trend=True, regime=True))))
rows.append(("v3rs: v3r, idle cash in IEF", run(topn(10, trend=True, regime=True, safe="IEF"))))
rows.append(("v4: v3r inverse-vol weights", run(topn(10, trend=True, regime=True, invvol=True))))
mom6 = Cm.shift(0) / Cm.shift(6) - 1
rows.append(("v5: top 10 6m mom, above 200d + regime", run(topn(10, trend=True, regime=True, look=mom6))))
# Dual momentum on ETFs: hold best of SPY/QQQ/EFA if its 12m return > SHY's, else best of IEF/TLT/GLD
m12 = Cm / Cm.shift(12) - 1
W = pd.DataFrame(0.0, index=ME, columns=C.columns)
for d in ME:
    risk = m12.loc[d, ["SPY","QQQ","EFA"]].dropna()
    if len(risk) and risk.max() > m12.loc[d, "SHY"]: W.loc[d, risk.idxmax()] = 1
    else:
        s = m12.loc[d, ["IEF","TLT","GLD"]].dropna()
        if len(s): W.loc[d, s.idxmax()] = 1
rows.append(("v6: ETF dual momentum", run(hold_monthly(W))))
report(rows)
