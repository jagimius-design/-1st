from datetime import datetime

import numpy as np
import pandas as pd

from stockanalyzer import strategy as S
from stockanalyzer.live import NY, market_open_now


def _closes(n_days=400, names=("A", "B", "C")):
    idx = pd.bdate_range("2024-01-01", periods=n_days)
    growth = {"A": 0.002, "B": 0.0, "C": -0.001}
    return pd.DataFrame({k: 100 * np.exp(growth[k] * np.arange(n_days)) for k in names}, index=idx)


def test_picks_strongest_momentum():
    assert S.pick_stocks(_closes(), top_n=2) == ["A", "B"]


def test_completed_months_drops_current_month():
    c = _closes()
    today = c.index[-1]
    done = S.completed_months(c, today)
    assert done.index[-1].to_period("M") < today.to_period("M")


def test_pick_ignores_last_month_move():
    """12-1 momentum skips the latest month: a jump in it must not change the pick."""
    c = _closes()
    me_last = S.month_end_closes(c).index[-1]
    c2 = c.copy()
    c2.loc[c2.index.to_period("M") == me_last.to_period("M"), "C"] *= 10
    assert S.pick_stocks(c, 1) == S.pick_stocks(c2, 1)


def test_exposure_scales_down_in_volatile_markets():
    rng = np.random.default_rng(1)
    idx = pd.bdate_range("2024-01-01", periods=100)
    calm = pd.DataFrame({"A": 100 * np.exp(np.cumsum(rng.normal(0, 0.005, 100)))}, index=idx)
    wild = pd.DataFrame({"A": 100 * np.exp(np.cumsum(rng.normal(0, 0.04, 100)))}, index=idx)
    assert S.exposure(calm, ["A"]) == 1.0
    assert S.exposure(wild, ["A"]) < 0.5


def test_market_hours():
    assert market_open_now(datetime(2026, 12, 14, 10, 0, tzinfo=NY))       # Monday 10:00
    assert not market_open_now(datetime(2026, 12, 14, 9, 0, tzinfo=NY))     # before open
    assert not market_open_now(datetime(2026, 12, 12, 12, 0, tzinfo=NY))    # Saturday
