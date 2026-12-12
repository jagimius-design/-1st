"""Iteration 5: changes with an economic reason, not more tuning."""
from strat import *
from iter3 import voltarget

SECTOR = {**dict.fromkeys("AAPL MSFT GOOGL META NVDA INTC CSCO ORCL IBM QCOM TXN ADBE CRM".split(), "tech"),
  **dict.fromkeys("AMZN HD LOW TGT MCD NKE SBUX F GM".split(), "consumer"),
  **dict.fromkeys("JPM BAC WFC C GS MS AXP USB".split(), "finance"),
  **dict.fromkeys("JNJ PFE MRK ABT LLY BMY AMGN GILD CVS UNH MDT".split(), "health"),
  **dict.fromkeys("XOM CVX COP SLB OXY".split(), "energy"),
  **dict.fromkeys("PG KO PEP WMT COST KHC MO PM CL KMB GIS".split(), "staples"),
  **dict.fromkeys("DIS CMCSA VZ T".split(), "media"),
  **dict.fromkeys("BA CAT GE MMM HON UPS LMT DE".split(), "industrial"),
  **dict.fromkeys("NEE DUK SO D".split(), "utility"), **dict.fromkeys("AMT SPG PLD".split(), "realestate")}
assert set(SECTOR) == set(STK), set(STK) ^ set(SECTOR)

mom3 = Cm.shift(1) / Cm.shift(3) - 1
mom6 = Cm.shift(1) / Cm.shift(6) - 1
blend = (mom.rank(axis=1, pct=True) + mom6.rank(axis=1, pct=True) + mom3.rank(axis=1, pct=True)) / 3

def picks_w(n=5, look=mom, max_sector=None, stocks=STK):
    W = pd.DataFrame(0.0, index=ME, columns=C.columns)
    for d in ME:
        m = look.loc[d, stocks].dropna().sort_values(ascending=False)
        chosen, count = [], {}
        for s in m.index:
            if max_sector and count.get(SECTOR[s], 0) >= max_sector: continue
            chosen.append(s); count[SECTOR[s]] = count.get(SECTOR[s], 0) + 1
            if len(chosen) == n: break
        W.loc[d, chosen] = 1 / n
    return hold_monthly(W)

def strat(n=5, look=mom, max_sector=None, safe=None, stocks=STK, tgt=.20):
    return voltarget(picks_w(n, look, max_sector, stocks), tgt, safe=safe)

# Asset-class trend (each ETF held while above its 10-month average, else short Treasuries)
ASSETS = ["SPY", "EFA", "IWM", "IEF", "TLT", "GLD"]
def gtaa():
    sma10 = Cm.rolling(10).mean()
    W = pd.DataFrame(0.0, index=ME, columns=C.columns)
    for d in ME:
        for a in ASSETS:
            on = Cm.loc[d, a] > sma10.loc[d, a]
            W.loc[d, a if on else "SHY"] += 1 / len(ASSETS)
    return hold_monthly(W)

spyW = pd.DataFrame({"SPY": 1.0}, index=C.index).reindex(columns=C.columns, fill_value=0)
base = strat()
cands = {
  "A: current live strategy (top5, vt20, cash 0%)": base,
  "B: A + idle cash in short Treasuries (SHY)": strat(safe="SHY"),
  "C: B + max 2 stocks per sector": strat(safe="SHY", max_sector=2),
  "D: C + blended 3/6/12m momentum": strat(safe="SHY", max_sector=2, look=blend),
  "E: C with top 8": strat(n=8, safe="SHY", max_sector=2),
  "F: asset-class trend (ETFs)": gtaa(),
  "G: 50% C + 50% asset-class trend": strat(safe="SHY", max_sector=2) * .5 + gtaa() * .5,
  "H: 60% SPY + 40% C": spyW * .6 + strat(safe="SHY", max_sector=2) * .4,
}
if __name__ == "__main__":
    rows = [("SPY buy and hold", run(spyW))] + [(k, run(W)) for k, W in cands.items()]
    report(rows)
