from iter5 import *
spy = run(spyW); sT, sS = stats(spy, *TRAIN), stats(spy, *TEST)
noN = [s for s in STK if s != "NVDA"]
G = lambda stocks: strat(safe=None, max_sector=2, stocks=stocks) * .5 + gtaa() * .5
print("Without NVDA:            TRAIN CAGR Sharpe MaxDD | TEST CAGR Sharpe MaxDD")
for name, W in [("A current", strat(stocks=noN)), ("C sector cap", strat(max_sector=2, stocks=noN)), ("G 50% C + 50% ETF trend", G(noN))]:
    a, b = stats(run(W), *TRAIN), stats(run(W), *TEST)
    print(f"  {name:22} {a[0]:+6.1%} {a[1]:5.2f} {a[2]:6.1%} | {b[0]:+6.1%} {b[1]:5.2f} {b[2]:6.1%}")
rng = np.random.default_rng(1); out = {k: [] for k in "ACG"}
for _ in range(150):
    sub = list(rng.choice(STK, int(len(STK) * .6), replace=False))
    for k, W in (("A", strat(stocks=sub)), ("C", strat(max_sector=2, stocks=sub)), ("G", G(sub))):
        a, b = stats(run(W), *TRAIN), stats(run(W), *TEST)
        out[k].append((a[0] - sT[0], a[1] - sT[1], b[0] - sS[0], b[1] - sS[1], b[2] - sS[2], b[0], b[2]))
print("\n150 random 60% stock subsets, TEST period vs SPY (13.9%/yr, Sharpe 0.84, worst -32%):")
for k, v in out.items():
    v = np.array(v)
    print(f"  {k}: return>SPY {np.mean(v[:,2]>0):4.0%}  Sharpe>SPY {np.mean(v[:,3]>0):4.0%}  smaller fall {np.mean(v[:,4]>0):4.0%}"
          f" | median return {np.median(v[:,5]):+.1%}, worst-case fall (5th pct) {np.percentile(v[:,6],5):.0%}"
          f" | TRAIN Sharpe>SPY {np.mean(v[:,1]>0):.0%}")
