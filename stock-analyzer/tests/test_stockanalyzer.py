import numpy as np
import pandas as pd
import pytest

from stockanalyzer.analyzer import analyze, score_series
from stockanalyzer.backtest import run_backtest
from stockanalyzer.data import synthetic_prices
from stockanalyzer.portfolio import Portfolio


def test_scores_do_not_look_ahead():
    """The score for a day must not change when future prices are added or altered."""
    df = synthetic_prices("TEST")
    full = score_series(df)["score"]
    cut = 600
    truncated = score_series(df.iloc[:cut])["score"]
    pd.testing.assert_series_equal(full.iloc[:cut], truncated, check_names=False)


def test_portfolio_buy_sell_accounting():
    pf = Portfolio(cash=1000, commission=1, slippage=0)
    pf.buy("d1", "X", 10, amount=1000)
    assert pf.positions["X"] == 99  # (1000 - 1 fee) // 10
    assert pf.cash == pytest.approx(1000 - 99 * 10 - 1)
    t = pf.sell("d2", "X", 12)
    assert t.pnl == pytest.approx(99 * 12 - 1 - (99 * 10 + 1))
    assert pf.positions == {}
    assert pf.value({}) == pytest.approx(1000 + t.pnl)


def test_cannot_overspend_or_oversell():
    pf = Portfolio(cash=100, commission=1, slippage=0)
    assert pf.buy("d", "X", 200, amount=100) is None
    assert pf.sell("d", "X", 10) is None
    assert pf.cash == 100


def test_backtest_runs_and_strategy_beats_hold_in_clean_uptrend_then_crash():
    idx = pd.bdate_range("2020-01-01", periods=700)
    up = np.linspace(100, 300, 450)
    down = np.linspace(300, 90, 250)
    close = np.concatenate([up, down])
    df = pd.DataFrame({"Open": close, "High": close, "Low": close, "Close": close, "Volume": 1.0}, index=idx)
    res = run_backtest({"X": df}, cash=10_000)
    # The analyzer should get out during the crash and so beat buy-and-hold.
    assert res.strategy.total_return > res.buy_hold.total_return
    assert res.grade()[0] in "AB"


def test_analyze_returns_a_recommendation():
    v = analyze("ABC", synthetic_prices("ABC"))
    assert v.recommendation in ("BUY", "HOLD / WAIT", "SELL / AVOID")
    assert -1 <= v.score <= 1


def test_paper_account_roundtrip(tmp_path):
    pf = Portfolio(cash=5000)
    pf.buy("d", "X", 50, shares=10)
    path = tmp_path / "acct.json"
    pf.save(path)
    loaded = Portfolio.load(path)
    assert loaded.positions == {"X": 10}
    assert loaded.trades[0].side == "BUY"
    assert loaded.starting_cash == 5000
