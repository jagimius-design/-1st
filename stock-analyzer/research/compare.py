"""Balanced and Growth (live code, replayed daily) against the S&P 500 and the Nasdaq-100."""
from lab import *
from stockanalyzer import strategy as S
cols = [c for c in S.SIGNAL_SYMBOLS if c in C.columns]

def replay(profile):
    W = pd.DataFrame(0.0, index=C.index, columns=C.columns)
    for d in C.index[C.index >= "2004-12-01"]:
        w, _ = S.target_weights(C[cols].loc[:d], d + pd.Timedelta(days=1), profile)
        for s, x in w.items(): W.at[d, s] = x
    return run(W)

R = {"Balanced": replay("balanced"), "Growth": replay("growth"),
     "S&P 500 (SPY)": run(pd.DataFrame({"SPY": 1.0}, index=C.index)),
     "Nasdaq-100 (QQQ)": run(pd.DataFrame({"QQQ": 1.0}, index=C.index))}
R = pd.DataFrame(R)["2005-01-01":]
R.to_csv("compare_returns.csv")

def line(name, r):
    eq = (1 + r).cumprod(); yrs = len(r) / 252
    cagr = eq.iloc[-1] ** (1 / yrs) - 1; vol = r.std() * np.sqrt(252)
    dd = eq / eq.cummax() - 1; mdd = dd.min()
    # longest time under water (days from a peak until it is regained)
    under = (dd < 0).astype(int); runs = under.groupby((under == 0).cumsum()).sum().max()
    return f"{name:18} {cagr:+6.1%}  {vol:5.1%}  {cagr/vol if vol else 0:5.2f}  {mdd:7.1%}  {runs/252:4.1f}y  x{eq.iloc[-1]:5.1f}"

for title, a, b in [("2005-2026 (all)", "2005", "2026"), ("2005-2016 (tuning)", "2005", "2016"), ("2017-2026 (test)", "2017", "2026")]:
    print(f"\n{title}\n{'':18} {'a year':>6}  {'swing':>5}  {'ret/risk':>5}  {'worst':>7}  {'under':>5}  growth of 1")
    for k in R: print(line(k, R[k][a:b]))

print("\nCalendar years")
yr = (1 + R).groupby(R.index.year).prod() - 1
print((yr * 100).round(1).to_string())
print("\nBeats per year: Balanced > SPY", (yr["Balanced"] > yr["S&P 500 (SPY)"]).sum(), "of", len(yr),
      "| Balanced > QQQ", (yr["Balanced"] > yr["Nasdaq-100 (QQQ)"]).sum(), "| Growth > SPY", (yr["Growth"] > yr["S&P 500 (SPY)"]).sum(),
      "| Growth > QQQ", (yr["Growth"] > yr["Nasdaq-100 (QQQ)"]).sum())

print("\nCrashes (change from start to end of each period)")
for name, a, b in [("2008 financial crisis", "2007-10-09", "2009-03-09"), ("2020 Covid crash", "2020-02-19", "2020-03-23"),
                   ("2022 bear market", "2022-01-03", "2022-10-12")]:
    print(f"  {name:24}" + "  ".join(f"{k.split(' ')[0]} {((1 + R[k][a:b]).prod() - 1):+6.1%}" for k in R))
