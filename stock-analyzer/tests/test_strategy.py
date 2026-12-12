from datetime import datetime

import numpy as np
import pandas as pd

from stockanalyzer import strategy as S
from stockanalyzer.live import NY, market_open_now


def _closes(growth, n_days=400):
    idx = pd.bdate_range("2024-01-01", periods=n_days)
    return pd.DataFrame({k: 100 * np.exp(g * np.arange(n_days)) for k, g in growth.items()}, index=idx)


def test_picks_strongest_momentum():
    c = _closes({"AAPL": .002, "XOM": .0, "KO": -.001})
    assert S.pick_stocks(c, top_n=2) == ["AAPL", "XOM"]


def test_max_two_per_sector():
    c = _closes({"AAPL": .003, "MSFT": .0029, "NVDA": .0028, "XOM": .001})  # three tech leaders
    assert S.pick_stocks(c, top_n=3) == ["AAPL", "MSFT", "XOM"]


def test_completed_months_drops_current_month():
    c = _closes({"AAPL": .001})
    assert S.completed_months(c, c.index[-1]).index[-1].to_period("M") < c.index[-1].to_period("M")


def test_pick_ignores_last_month_move():
    """12-1 momentum skips the latest month: a jump in it must not change the pick."""
    c = _closes({"AAPL": .002, "KO": .0})
    last = S.month_end_closes(c).index[-1].to_period("M")
    c2 = c.copy()
    c2.loc[c2.index.to_period("M") == last, "KO"] *= 10
    assert S.pick_stocks(c, 1) == S.pick_stocks(c2, 1)


def test_exposure_scales_down_in_volatile_markets():
    rng = np.random.default_rng(1)
    idx = pd.bdate_range("2024-01-01", periods=100)
    calm = pd.DataFrame({"A": 100 * np.exp(np.cumsum(rng.normal(0, 0.005, 100)))}, index=idx)
    wild = pd.DataFrame({"A": 100 * np.exp(np.cumsum(rng.normal(0, 0.04, 100)))}, index=idx)
    assert S.exposure(calm, ["A"]) == 1.0
    assert S.exposure(wild, ["A"]) < 0.5


def test_fund_trend_moves_falling_funds_to_short_treasuries():
    g = {f: .001 for f in S.FUNDS}
    g["TLT"] = -.002
    w = S.fund_weights(_closes(g))
    assert "TLT" not in w and abs(w[S.SAFE] - 1 / 6) < 1e-9 and abs(sum(w.values()) - 1) < 1e-9


def test_balanced_weights_add_up_and_ignore_today():
    g = {s: .0005 * (i % 7) for i, s in enumerate(S.SIGNAL_SYMBOLS)}
    c = _closes(g)
    today = c.index[-1]
    w, info = S.target_weights(c, today, "balanced")
    assert sum(w.values()) <= 1 + 1e-9 and len(info["picks"]) == 5
    assert abs(sum(v for k, v in w.items() if k in S.FUNDS + [S.SAFE]) - 0.5) < 1e-9
    c2 = c.copy(); c2.iloc[-1] *= 3            # today's prices must not change the decision
    assert S.target_weights(c2, today, "balanced")[0] == w


def test_market_hours():
    assert market_open_now(datetime(2026, 12, 14, 10, 0, tzinfo=NY))
    assert not market_open_now(datetime(2026, 12, 14, 9, 0, tzinfo=NY))
    assert not market_open_now(datetime(2026, 12, 12, 12, 0, tzinfo=NY))
