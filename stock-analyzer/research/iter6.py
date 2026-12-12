from iter5 import *
def gtaa_of(assets):
    sma10 = Cm.rolling(10).mean(); W = pd.DataFrame(0.0, index=ME, columns=C.columns)
    for d in ME:
        for a in assets:
            W.loc[d, a if Cm.loc[d, a] > sma10.loc[d, a] else "SHY"] += 1 / len(assets)
    return hold_monthly(W)
Cs = strat(max_sector=2)
rows = [("SPY", run(spyW))]
for name, A in [("6 funds SPY EFA IWM IEF TLT GLD", ASSETS), ("4 funds SPY IEF TLT GLD", ["SPY","IEF","TLT","GLD"]), ("5 funds + EFA", ["SPY","EFA","IEF","TLT","GLD"])]:
    rows.append((f"trend {name}", run(gtaa_of(A))))
    rows.append((f"Balanced with {name}", run(Cs * .5 + gtaa_of(A) * .5)))
report(rows)
