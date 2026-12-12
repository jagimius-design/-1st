from strat import *
from iter3 import voltarget
import strat
spy = run(pd.DataFrame({"SPY": 1.0}, index=C.index))
def strat_r(n, tgt, stocks):
    W = pd.DataFrame(0.0, index=ME, columns=C.columns)
    for d in ME:
        m = mom.loc[d, stocks].dropna(); W.loc[d, m.nlargest(n).index] = 1 / n
    return run(voltarget(hold_monthly(W), tgt))
print("Parameter grid: TEST CAGR / Sharpe / MaxDD   (SPY: +13.9% 0.84 -32.0%)")
for n in (3, 5, 8, 10):
    line = f"top {n:2}: "
    for tgt in (.15, .20, .25):
        a = stats(strat_r(n, tgt, STK), *TEST); line += f" | tgt {tgt:.0%}: {a[0]:+.1%} {a[1]:.2f} {a[2]:.0%}"
    print(line)
print("\nWithout NVDA (top5, 20%):")
r = strat_r(5, .20, [s for s in STK if s != "NVDA"])
for P in (TRAIN, TEST): print(" ", P, "CAGR %+.1f%% Sharpe %.2f MaxDD %.1f%%" % tuple(x*100 if i!=1 else x for i, x in enumerate(stats(r, *P))))
print("\n200 random 60% subsets of the stocks (top5, 20%): share that beat SPY")
rng = np.random.default_rng(0); res = []
spyT, spyS = stats(spy, *TRAIN), stats(spy, *TEST)
for _ in range(200):
    sub = list(rng.choice(STK, int(len(STK) * .6), replace=False)); r = strat_r(5, .20, sub)
    a, b = stats(r, *TRAIN), stats(r, *TEST); res.append((a[0]-spyT[0], a[1]-spyT[1], b[0]-spyS[0], b[1]-spyS[1], b[2]-spyS[2]))
res = np.array(res)
print(f"  TRAIN: higher return {np.mean(res[:,0]>0):.0%}, higher Sharpe {np.mean(res[:,1]>0):.0%}")
print(f"  TEST:  higher return {np.mean(res[:,2]>0):.0%}, higher Sharpe {np.mean(res[:,3]>0):.0%}, smaller worst fall {np.mean(res[:,4]>0):.0%}")
print(f"  TEST median extra return a year {np.median(res[:,2]):+.1%}, 10th pct {np.percentile(res[:,2],10):+.1%}, 90th {np.percentile(res[:,2],90):+.1%}")
