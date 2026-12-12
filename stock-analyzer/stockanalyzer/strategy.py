"""The strategy chosen by the research in research/RESULTS.md: momentum with volatility targeting.

Once a month, hold the TOP_N stocks with the strongest 12-1 month momentum (return from 12 months
ago to 1 month ago), equal weight. Every day, scale total exposure so the portfolio's recent
volatility is near VOL_TARGET (never above 100% invested); the rest stays in cash.

Out-of-sample (2017-2026) it matched the S&P 500's return with about a third smaller worst fall.
It did NOT reliably beat the market's return once one lucky stock (NVDA) was removed.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

UNIVERSE = """AAPL MSFT AMZN GOOGL META NVDA INTC CSCO ORCL IBM QCOM TXN ADBE CRM
JPM BAC WFC C GS MS AXP USB JNJ PFE MRK ABT LLY BMY AMGN GILD CVS UNH MDT
XOM CVX COP SLB OXY PG KO PEP WMT COST MCD NKE SBUX HD LOW TGT DIS CMCSA VZ T
BA CAT GE MMM HON UPS LMT DE F GM NEE DUK SO D AMT SPG PLD KHC MO PM CL KMB GIS""".split()
BENCHMARK = "SPY"
TOP_N = 5
VOL_TARGET = 0.20
VOL_LOOKBACK = 21  # trading days


def month_end_closes(closes: pd.DataFrame) -> pd.DataFrame:
    """Close on the last trading day of each month."""
    return closes.groupby(closes.index.to_period("M")).tail(1)


def pick_stocks(closes: pd.DataFrame, top_n: int = TOP_N) -> list[str]:
    """Top momentum names using only COMPLETED months in `closes`.

    `closes` must end on a month-end (the backtest) or the caller must drop the current,
    unfinished month first (live trading); see completed_months().
    """
    me = month_end_closes(closes)
    if len(me) < 13:
        return []
    mom = (me.iloc[-2] / me.iloc[-13] - 1).dropna()  # 12 months ago -> 1 month ago
    return list(mom.nlargest(top_n).index)


def completed_months(closes: pd.DataFrame, today: pd.Timestamp) -> pd.DataFrame:
    """Drop rows from the current (unfinished) month."""
    return closes[closes.index.to_period("M") < today.to_period("M")]


def exposure(closes: pd.DataFrame, names: list[str], target: float = VOL_TARGET, lookback: int = VOL_LOOKBACK) -> float:
    """Fraction of the account to invest, from the recent volatility of an equal-weight basket of `names`."""
    if not names:
        return 0.0
    rets = closes[names].pct_change().iloc[-lookback:].mean(axis=1)
    vol = rets.std() * np.sqrt(252)
    if not np.isfinite(vol) or vol <= 0:
        return 1.0
    return float(min(1.0, target / vol))
