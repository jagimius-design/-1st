from strat import *
rows = [("B: SPY buy and hold", run(pd.DataFrame({"SPY": 1.0}, index=C.index)))]

def voltarget(W, target, lb=21, cap=1.0, safe=None):
    """Scale daily exposure so the strategy's recent volatility is near target (uses past returns only)."""
    raw = run(W)
    rv = raw.rolling(lb).std().shift(1) * np.sqrt(252)
    k = (target / rv).clip(upper=cap).fillna(1.0)
    Ws = W.mul(k, axis=0)
    if safe: Ws[safe] = Ws[safe] + (1 - Ws.sum(axis=1)).clip(lower=0)
    return Ws

m12spy = (Cm["SPY"] / Cm["SPY"].shift(12) - 1) > 0
def topn_regime(n, reg):
    W = topn(n).loc[ME] if False else None
    W = pd.DataFrame(0.0, index=ME, columns=C.columns)
    for d in ME:
        if not reg.loc[d]: continue
        m = mom.loc[d, STK].dropna(); pick = m.nlargest(n).index
        W.loc[d, pick] = 1 / n
    return hold_monthly(W)

base10, base5 = topn(10), topn(5)
cands = {
  "v7: top10 mom, vol target 15%": voltarget(base10, .15),
  "v7b: top10 mom, vol target 20%": voltarget(base10, .20),
  "v7c: top5 mom, vol target 20%": voltarget(base5, .20),
  "v7d: top10 mom, vol target 15%, 63d": voltarget(base10, .15, lb=63),
  "v8: top10 mom, out if SPY 12m return < 0": topn_regime(10, m12spy),
  "v9: 50% top10 mom + 50% SPY": base10 * .5 + pd.DataFrame({"SPY": .5}, index=C.index).reindex(columns=C.columns, fill_value=0),
  "v9b: 50/50 blend, vol target 15%": None,
}
cands["v9b: 50/50 blend, vol target 15%"] = voltarget(cands["v9: 50% top10 mom + 50% SPY"], .15)
for k, W in cands.items(): rows.append((k, run(W)))
if __name__ == "__main__":
    report(rows)
