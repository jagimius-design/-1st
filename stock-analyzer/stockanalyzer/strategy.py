"""The strategy chosen by the research in research/RESULTS.md.

Two parts, decided from completed days and months only:

* Momentum stocks: each month the TOP_N stocks with the strongest 12-1 month momentum
  (return from 12 months ago to 1 month ago), at most MAX_PER_SECTOR from one sector, equal weight.
  Every day their total size is scaled so their recent volatility is near VOL_TARGET (never above
  100%); the rest stays in cash.
* Asset-class trend (Balanced profile only): six funds (US large and small companies,
  developed markets outside the US, 7-10 and 20+ year US Treasuries, gold). Each gets 1/6 while
  its month-end price is above its 10-month average; otherwise that 1/6 goes to short Treasuries.

Profiles:
  growth   = 100% momentum stocks
  balanced = 50% momentum stocks + 50% asset-class trend   (the default)

Out of sample (2017-2026) Balanced made about 13% a year with a worst fall of about -15%
(S&P 500: 13.9% a year, worst fall -32%). It trails the index in strong bull markets and was
well ahead of it in 2005-2016. Not a promise of future results.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

SECTOR = {
    **dict.fromkeys("AAPL MSFT GOOGL META NVDA INTC CSCO ORCL IBM QCOM TXN ADBE CRM".split(), "tech"),
    **dict.fromkeys("AMZN HD LOW TGT MCD NKE SBUX F GM".split(), "consumer"),
    **dict.fromkeys("JPM BAC WFC C GS MS AXP USB".split(), "finance"),
    **dict.fromkeys("JNJ PFE MRK ABT LLY BMY AMGN GILD CVS UNH MDT".split(), "health"),
    **dict.fromkeys("XOM CVX COP SLB OXY".split(), "energy"),
    **dict.fromkeys("PG KO PEP WMT COST KHC MO PM CL KMB GIS".split(), "staples"),
    **dict.fromkeys("DIS CMCSA VZ T".split(), "media"),
    **dict.fromkeys("BA CAT GE MMM HON UPS LMT DE".split(), "industrial"),
    **dict.fromkeys("NEE DUK SO D".split(), "utility"),
    **dict.fromkeys("AMT SPG PLD".split(), "realestate"),
}
UNIVERSE = list(SECTOR)
FUNDS = ["SPY", "EFA", "IWM", "IEF", "TLT", "GLD"]
SAFE = "SHY"
BENCHMARK = "SPY"
SIGNAL_SYMBOLS = UNIVERSE + FUNDS + [SAFE]

TOP_N = 5
MAX_PER_SECTOR = 2
VOL_TARGET = 0.20
VOL_LOOKBACK = 21  # trading days
FUND_SMA_MONTHS = 10
PROFILES = {"balanced": 0.5, "growth": 1.0}  # share of the budget in momentum stocks

# Where each fund is actually bought. "us": the US-listed fund itself. "eu": a UCITS fund in USD on
# the London Stock Exchange tracking the same thing (US-listed funds are not sold to EU/UK retail
# investors). Values: (IBKR symbol, IBKR exchange, Yahoo symbol for the price).
FUND_LISTINGS = {
    "us": {f: (f, "SMART", f) for f in FUNDS + [SAFE]},
    "eu": {
        "SPY": ("CSPX", "LSEETF", "CSPX.L"),  # iShares Core S&P 500 UCITS ETF USD (Acc)
        "EFA": ("EXUS", "LSEETF", "EXUS.L"),  # Xtrackers MSCI World ex USA UCITS ETF 1C
        "IWM": ("R2US", "LSEETF", "R2US.L"),  # SPDR Russell 2000 US Small Cap UCITS ETF
        "IEF": ("CBU0", "LSEETF", "CBU0.L"),  # iShares $ Treasury Bond 7-10yr UCITS ETF USD (Acc)
        "TLT": ("IDTL", "LSEETF", "IDTL.L"),  # iShares $ Treasury Bond 20+yr UCITS ETF USD (Dist)
        "GLD": ("IGLN", "LSEETF", "IGLN.L"),  # iShares Physical Gold ETC
        "SHY": ("IB01", "LSEETF", "IB01.L"),  # iShares $ Treasury Bond 0-1yr UCITS ETF USD (Acc)
    },
}


def month_end_closes(closes: pd.DataFrame) -> pd.DataFrame:
    """Close on the last trading day of each month."""
    return closes.groupby(closes.index.to_period("M")).tail(1)


def completed_months(closes: pd.DataFrame, today: pd.Timestamp) -> pd.DataFrame:
    """Drop rows from the current (unfinished) month."""
    return closes[closes.index.to_period("M") < today.to_period("M")]


def pick_stocks(closes: pd.DataFrame, top_n: int = TOP_N, max_per_sector: int | None = MAX_PER_SECTOR) -> list[str]:
    """Top momentum stocks from `closes`, which must hold only completed months."""
    me = month_end_closes(closes[[c for c in closes.columns if c in SECTOR]])
    if len(me) < 13:
        return []
    mom = (me.iloc[-2] / me.iloc[-13] - 1).dropna().sort_values(ascending=False)  # 12 -> 1 month ago
    chosen, count = [], {}
    for s in mom.index:
        if max_per_sector and count.get(SECTOR[s], 0) >= max_per_sector:
            continue
        chosen.append(s)
        count[SECTOR[s]] = count.get(SECTOR[s], 0) + 1
        if len(chosen) == top_n:
            break
    return chosen


def exposure(closes: pd.DataFrame, names: list[str], target: float = VOL_TARGET, lookback: int = VOL_LOOKBACK) -> float:
    """Fraction to invest, from the recent volatility of an equal-weight basket of `names`."""
    if not names:
        return 0.0
    rets = closes[names].pct_change().iloc[-lookback:].mean(axis=1)
    vol = rets.std() * np.sqrt(252)
    if not np.isfinite(vol) or vol <= 0:
        return 1.0
    return float(min(1.0, target / vol))


def fund_weights(closes: pd.DataFrame) -> dict[str, float]:
    """Asset-class trend weights from `closes` holding only completed months."""
    me = month_end_closes(closes[FUNDS])
    if len(me) < FUND_SMA_MONTHS:
        return {SAFE: 1.0}
    sma = me.iloc[-FUND_SMA_MONTHS:].mean()
    w: dict[str, float] = {}
    for f in FUNDS:
        key = f if me[f].iloc[-1] > sma[f] else SAFE
        w[key] = w.get(key, 0.0) + 1 / len(FUNDS)
    return w


def target_weights(closes: pd.DataFrame, today: pd.Timestamp, profile: str = "balanced") -> tuple[dict[str, float], dict]:
    """Share of the budget for each signal symbol on `today`.

    `closes` holds daily closes for SIGNAL_SYMBOLS; rows from `today` itself are ignored, so the
    result uses only information available before today's trading.
    """
    past = closes[closes.index < today.normalize()]
    months = completed_months(past, today)
    stock_share = PROFILES[profile]
    picks = pick_stocks(months)
    expo = exposure(past, picks)
    w: dict[str, float] = {s: stock_share * expo / len(picks) for s in picks} if picks else {}
    if stock_share < 1:
        for f, x in fund_weights(months).items():
            w[f] = w.get(f, 0.0) + (1 - stock_share) * x
    return w, {"picks": picks, "exposure": expo, "profile": profile}
