from lab import *
from stockanalyzer import strategy as S
uni = [t for t in S.UNIVERSE if t in C.columns]
W = pd.DataFrame(0.0, index=C.index, columns=C.columns)
picks, month = [], None
for i, d in enumerate(C.index):
    if d < pd.Timestamp("2016-10-01"): continue
    m = d.to_period("M")
    if m != month:  # first day of a new month: pick from completed months (data up to yesterday)
        month = m; picks = S.pick_stocks(S.completed_months(C[uni].iloc[:i], d))
    # decision at close d (data <= d), executed next open — matches lab.run
    e = S.exposure(C[uni].iloc[:i + 1], picks)
    W.loc[d, picks] = e / len(picks)
r = run(W)
a = stats(r, *TEST); print(f"module replay TEST: CAGR {a[0]:+.1%} Sharpe {a[1]:.2f} MaxDD {a[2]:.1%}")
