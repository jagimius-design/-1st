"""Replay stockanalyzer.strategy.target_weights day by day and score it like the research."""
import sys
from lab import *
from stockanalyzer import strategy as S
profile = sys.argv[1] if len(sys.argv) > 1 else "balanced"
cols = [c for c in S.SIGNAL_SYMBOLS if c in C.columns]
W = pd.DataFrame(0.0, index=C.index, columns=C.columns)
cache = {}
for d in C.index[C.index >= "2016-10-01"]:
    # Decide after day d's close for the next session: everything up to and including d is known.
    w, _ = S.target_weights(C[cols].loc[:d], d + pd.Timedelta(days=1), profile)
    for s, x in w.items(): W.at[d, s] = x
r = run(W)
for name, P in (("TEST", TEST),):
    a = stats(r, *P); print(f"module replay {profile} {name}: CAGR {a[0]:+.1%} Sharpe {a[1]:.2f} MaxDD {a[2]:.1%}")
