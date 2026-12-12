from lab import *
from stockanalyzer.analyzer import score_series
avail = C[STK].notna()
rows = []
# Benchmarks
rows.append(("B: SPY buy and hold", run(pd.DataFrame({"SPY": 1.0}, index=C.index))))
ew = avail.div(avail.sum(axis=1), axis=0)
rows.append(("B: equal-weight all stocks (monthly)", run(hold_monthly(ew.loc[ME]))))

# v0: the original analyzer, each stock its own slot
pos = pd.DataFrame(0.0, index=C.index, columns=STK)
for t in STK:
    df = pd.DataFrame({"Open": O[t], "High": C[t], "Low": C[t], "Close": C[t], "Volume": 0}).dropna()
    s = score_series(df)["score"]
    p, inpos = [], False
    for v in s.values:
        if not inpos and v >= 0.3: inpos = True
        elif inpos and v <= -0.1: inpos = False
        p.append(1.0 if inpos else 0.0)
    pos[t] = pd.Series(p, index=s.index)
rows.append(("v0: original analyzer (score)", run(pos.div(avail.sum(axis=1), axis=0))))

# v1: simple trend: hold stock if above 200-day average
sma200 = C.rolling(200).mean()
tr = (C[STK] > sma200[STK]).astype(float)
rows.append(("v1: each stock above 200-day avg (daily)", run(tr.div(avail.sum(axis=1), axis=0))))
rows.append(("v1m: same, checked monthly", run(hold_monthly(tr.div(avail.sum(axis=1), axis=0).loc[ME]))))
report(rows)
