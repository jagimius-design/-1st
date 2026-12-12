"""Price data loading: Yahoo Finance (real), CSV files, or a synthetic market (offline testing)."""
from __future__ import annotations

import hashlib
from pathlib import Path

import numpy as np
import pandas as pd

COLUMNS = ["Open", "High", "Low", "Close", "Volume"]


def load_prices(ticker: str, source: str = "yahoo", period: str = "5y", csv_dir: str | None = None) -> pd.DataFrame:
    """Return a daily OHLCV DataFrame indexed by date, oldest first."""
    if source == "yahoo":
        df = _from_yahoo(ticker, period)
    elif source == "csv":
        df = _from_csv(ticker, csv_dir or ".")
    elif source == "synthetic":
        df = synthetic_prices(ticker)
    else:
        raise ValueError(f"Unknown data source: {source}")
    df = df.dropna(subset=["Close"]).sort_index()
    if len(df) < 60:
        raise ValueError(f"Not enough price history for {ticker} ({len(df)} rows; need at least 60)")
    return df


def _from_yahoo(ticker: str, period: str) -> pd.DataFrame:
    try:
        import yfinance as yf
    except ImportError as e:  # pragma: no cover
        raise RuntimeError("yfinance is not installed: pip install yfinance (or use --source synthetic/csv)") from e
    df = yf.download(ticker, period=period, interval="1d", auto_adjust=True, progress=False)
    if df is None or df.empty:
        raise RuntimeError(f"No data returned from Yahoo Finance for {ticker}")
    if isinstance(df.columns, pd.MultiIndex):  # newer yfinance returns (field, ticker) columns
        df.columns = df.columns.get_level_values(0)
    return df[COLUMNS].astype(float)


def _from_csv(ticker: str, csv_dir: str) -> pd.DataFrame:
    """Read <csv_dir>/<TICKER>.csv with a Date column and at least Close (Open/High/Low/Volume optional)."""
    path = Path(csv_dir) / f"{ticker.upper()}.csv"
    if not path.exists():
        raise FileNotFoundError(f"CSV not found: {path}")
    df = pd.read_csv(path)
    df.columns = [c.strip().capitalize() for c in df.columns]
    if "Adj close" in df.columns:
        df["Close"] = df["Adj close"]
    df["Date"] = pd.to_datetime(df["Date"])
    df = df.set_index("Date")
    for col in ("Open", "High", "Low"):
        if col not in df.columns:
            df[col] = df["Close"]
    if "Volume" not in df.columns:
        df["Volume"] = 0.0
    return df[COLUMNS].astype(float)


def synthetic_prices(ticker: str, days: int = 1260, start: str = "2021-12-13") -> pd.DataFrame:
    """Deterministic fake market for a ticker: regime-switching geometric Brownian motion.

    Bull and bear regimes give trends for the strategy to find (or fail to find). The data is NOT
    real; it exists so the whole pipeline can be exercised offline and reproducibly.
    """
    seed = int(hashlib.sha256(ticker.upper().encode()).hexdigest(), 16) % (2**32)
    rng = np.random.default_rng(seed)
    base_drift = rng.uniform(-0.05, 0.20) / 252
    vol = rng.uniform(0.15, 0.45) / np.sqrt(252)

    rets = np.empty(days)
    regime = 1
    for i in range(days):
        if rng.random() < 1 / 120:  # regimes last ~6 months on average
            regime = -regime
        drift = base_drift + (0.35 if regime > 0 else -0.45) / 252
        rets[i] = drift + vol * rng.standard_normal()

    close = rng.uniform(20, 300) * np.exp(np.cumsum(rets))
    gap = vol * 0.3 * rng.standard_normal(days)
    open_ = np.concatenate([[close[0]], close[:-1]]) * np.exp(gap)
    high = np.maximum(open_, close) * (1 + np.abs(rng.normal(0, vol / 2, days)))
    low = np.minimum(open_, close) * (1 - np.abs(rng.normal(0, vol / 2, days)))
    volume = rng.integers(1_000_000, 10_000_000, days).astype(float)
    idx = pd.bdate_range(start=start, periods=days)
    return pd.DataFrame({"Open": open_, "High": high, "Low": low, "Close": close, "Volume": volume}, index=idx)
