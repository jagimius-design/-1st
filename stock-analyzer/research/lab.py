import numpy as np, pandas as pd, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
C = pd.read_csv("close.csv", index_col=0, parse_dates=True).drop(columns=["WBA"])
O = pd.read_csv("open.csv", index_col=0, parse_dates=True)[C.columns]
O = O.fillna(C)
ETF = ["SPY","QQQ","IWM","EFA","TLT","IEF","GLD","SHY"]
STK = [c for c in C.columns if c not in ETF]
COST = 0.001  # one-way, commission + slippage
ret_oo = (O.shift(-1) / O - 1).fillna(0)   # return from open t to open t+1

def run(W, name=""):
    """W: target weights decided at close t (only data <= t). Filled at open t+1."""
    W = W.reindex(C.index).fillna(0)
    held = W.shift(1).fillna(0)              # in force from open t
    turn = held.diff().abs().sum(axis=1).fillna(0)
    r = (held * ret_oo).sum(axis=1) - turn * COST
    return r.shift(1).fillna(0)              # realised at open t+1; align as day's return

def stats(r, a, b):
    r = r[a:b]; eq = (1 + r).cumprod(); yrs = len(r) / 252
    cagr = eq.iloc[-1] ** (1 / yrs) - 1; sh = r.mean() / r.std() * np.sqrt(252)
    dd = (eq / eq.cummax() - 1).min()
    return cagr, sh, dd

def monthly(df):  # last trading day of each month
    return df.index.to_series().groupby(df.index.to_period("M")).max().values

ME = monthly(C)
def hold_monthly(Wm):
    """Weights set only on month-ends, then held."""
    return Wm.reindex(C.index).ffill().fillna(0)

TRAIN, TEST = ("2005-01-01", "2016-12-31"), ("2017-01-01", "2026-12-31")
def report(rows):
    print(f"{'strategy':44}|{'TRAIN  CAGR  Sharpe  MaxDD':>28} |{'TEST  CAGR  Sharpe  MaxDD':>27}")
    for name, r in rows:
        a = stats(r, *TRAIN); b = stats(r, *TEST)
        print(f"{name:44}| {a[0]:+7.1%} {a[1]:6.2f} {a[2]:7.1%}    | {b[0]:+7.1%} {b[1]:6.2f} {b[2]:7.1%}")
