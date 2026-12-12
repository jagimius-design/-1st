"""Technical analysis: indicators and a buy/hold/sell score.

Every indicator uses only data up to and including each day (rolling/ewm windows), so the score
series can be used in a backtest without peeking at the future.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

# How much each signal counts toward the final score. Each signal is in [-1, 1].
WEIGHTS = {
    "trend": 0.25,       # price vs 50-day average
    "golden_cross": 0.20,  # 50-day vs 200-day average
    "momentum": 0.20,    # 6-month return
    "macd": 0.15,        # MACD histogram direction
    "rsi": 0.10,         # overbought / oversold
    "volatility": 0.10,  # calm markets favoured over wild ones
}

BUY_THRESHOLD = 0.30
SELL_THRESHOLD = -0.10


def rsi(close: pd.Series, period: int = 14) -> pd.Series:
    delta = close.diff()
    gain = delta.clip(lower=0).ewm(alpha=1 / period, adjust=False).mean()
    loss = (-delta.clip(upper=0)).ewm(alpha=1 / period, adjust=False).mean()
    rs = gain / loss.replace(0, np.nan)
    return (100 - 100 / (1 + rs)).fillna(100)


def indicators(df: pd.DataFrame) -> pd.DataFrame:
    close = df["Close"]
    out = pd.DataFrame(index=df.index)
    out["close"] = close
    out["sma50"] = close.rolling(50, min_periods=50).mean()
    out["sma200"] = close.rolling(200, min_periods=200).mean()
    ema12 = close.ewm(span=12, adjust=False).mean()
    ema26 = close.ewm(span=26, adjust=False).mean()
    out["macd"] = ema12 - ema26
    out["macd_signal"] = out["macd"].ewm(span=9, adjust=False).mean()
    out["macd_hist"] = out["macd"] - out["macd_signal"]
    out["rsi"] = rsi(close)
    out["mom6m"] = close.pct_change(126)
    daily = close.pct_change()
    out["vol20"] = daily.rolling(20).std() * np.sqrt(252)
    out["vol_long"] = daily.rolling(252, min_periods=60).std() * np.sqrt(252)
    return out


def signals(ind: pd.DataFrame) -> pd.DataFrame:
    """Turn indicators into signals in [-1, 1] (positive = bullish)."""
    s = pd.DataFrame(index=ind.index)
    s["trend"] = np.tanh((ind["close"] / ind["sma50"] - 1) * 20)
    # Fall back to the 50-day trend while there is not yet 200 days of history.
    s["golden_cross"] = np.tanh((ind["sma50"] / ind["sma200"] - 1) * 20).fillna(s["trend"])
    s["momentum"] = np.tanh(ind["mom6m"] * 4).fillna(0)
    s["macd"] = np.tanh(ind["macd_hist"] / (ind["close"] * 0.005))
    # RSI: >70 overbought (bearish), <30 oversold (bullish), linear in between.
    s["rsi"] = ((50 - ind["rsi"]) / 20).clip(-1, 1)
    # Volatility now vs its own history: spikes are bearish.
    s["volatility"] = np.tanh((1 - ind["vol20"] / ind["vol_long"]) * 2).fillna(0)
    return s


def score_series(df: pd.DataFrame) -> pd.DataFrame:
    ind = indicators(df)
    sig = signals(ind)
    total = sum(sig[name] * w for name, w in WEIGHTS.items())
    ind["score"] = total
    ind.loc[ind["sma50"].isna(), "score"] = np.nan  # not enough history to judge
    return ind.join(sig, rsuffix="_sig")


@dataclass
class Verdict:
    ticker: str
    date: str
    price: float
    score: float
    recommendation: str
    reasons: list[str] = field(default_factory=list)

    def report(self) -> str:
        lines = [
            f"{self.ticker}  {self.date}  price {self.price:,.2f}",
            f"Score: {self.score:+.2f}  (range -1 to +1; buy above {BUY_THRESHOLD:+.2f}, sell below {SELL_THRESHOLD:+.2f})",
            f"Recommendation: {self.recommendation}",
            "Why:",
        ]
        lines += [f"  - {r}" for r in self.reasons]
        return "\n".join(lines)


def analyze(ticker: str, df: pd.DataFrame) -> Verdict:
    s = score_series(df)
    row = s.iloc[-1]
    score = float(row["score"]) if not np.isnan(row["score"]) else 0.0
    if score >= BUY_THRESHOLD:
        rec = "BUY"
    elif score <= SELL_THRESHOLD:
        rec = "SELL / AVOID"
    else:
        rec = "HOLD / WAIT"

    reasons = []
    reasons.append(
        f"Price is {abs(row['close'] / row['sma50'] - 1):.1%} {'above' if row['close'] > row['sma50'] else 'below'} its 50-day average"
    )
    if not np.isnan(row["sma200"]):
        cross = "above" if row["sma50"] > row["sma200"] else "below"
        reasons.append(f"50-day average is {cross} the 200-day average ({'uptrend' if cross == 'above' else 'downtrend'})")
    if not np.isnan(row["mom6m"]):
        reasons.append(f"6-month return: {row['mom6m']:+.1%}")
    reasons.append(f"MACD histogram is {'positive (momentum building)' if row['macd_hist'] > 0 else 'negative (momentum fading)'}")
    r = row["rsi"]
    state = "overbought" if r > 70 else "oversold" if r < 30 else "neutral"
    reasons.append(f"RSI(14) = {r:.0f} ({state})")
    if not np.isnan(row["vol20"]):
        reasons.append(f"Volatility (20-day, annualised): {row['vol20']:.0%}")

    return Verdict(ticker.upper(), str(s.index[-1].date()), float(row["close"]), score, rec, reasons)
