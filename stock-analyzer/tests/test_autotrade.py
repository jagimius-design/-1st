from pathlib import Path

import pytest

from stockanalyzer import autotrade as A
from stockanalyzer.broker import FakeBroker, Holding

PICKS = ["AAPL", "MSFT", "XOM", "KO", "JPM"]
PRICES = {"AAPL": 200.0, "MSFT": 400.0, "XOM": 100.0, "KO": 60.0, "JPM": 250.0, "INTC": 50.0, "VOO": 500.0}


def sig(expo=1.0):
    return PICKS, expo, PRICES


def go(broker, tmp_path, max_capital=10_000, execute=True, live=False, expo=1.0):
    return A.run(broker, max_capital, execute, live, Path(tmp_path), force=True, today_signals=sig(expo))


def test_buys_picks_within_budget(tmp_path):
    b = FakeBroker(cash=50_000, prices=PRICES)
    assert go(b, tmp_path, max_capital=10_000) == 0
    spent = 50_000 - b.cash
    assert 9_000 < spent <= 10_000                    # manages only max_capital, not all cash
    assert {o.symbol for o in b.submitted} == set(PICKS)
    assert all(o.side == "BUY" for o in b.submitted)


def test_second_run_makes_no_orders(tmp_path):
    b = FakeBroker(cash=10_000, prices=PRICES)
    go(b, tmp_path); n = len(b.submitted)
    go(b, tmp_path)
    assert len(b.submitted) == n


def test_sells_dropped_pick_but_never_touches_other_holdings(tmp_path):
    b = FakeBroker(cash=1_000, prices=PRICES, qty={"INTC": 40, "VOO": 10})  # VOO not in strategy universe
    go(b, tmp_path)
    assert b.qty["INTC"] == 0                          # strategy stock no longer picked: sold
    assert b.qty["VOO"] == 10                          # user's own holding: untouched
    assert not any(o.symbol == "VOO" for o in b.submitted)


def test_never_spends_more_than_cash(tmp_path):
    b = FakeBroker(cash=3_000, prices=PRICES)
    go(b, tmp_path, max_capital=10_000)
    assert b.cash >= 0


def test_scales_down_with_exposure(tmp_path):
    b = FakeBroker(cash=10_000, prices=PRICES)
    go(b, tmp_path, expo=0.5)
    assert 4_000 < 10_000 - b.cash <= 5_000


def test_dry_run_sends_nothing(tmp_path):
    b = FakeBroker(cash=10_000, prices=PRICES)
    go(b, tmp_path, execute=False)
    assert b.submitted == []


def test_refuses_live_account_without_flag(tmp_path):
    b = FakeBroker(cash=10_000, prices=PRICES, is_paper=False, account="U1234567")
    assert go(b, tmp_path) == 2 and b.submitted == []
    assert go(b, tmp_path, live=True) == 0 and b.submitted


def test_stop_file_and_open_orders_block_trading(tmp_path):
    b = FakeBroker(cash=10_000, prices=PRICES, pending={"AAPL"})
    assert go(b, tmp_path) == 3 and b.submitted == []
    (tmp_path / "STOP").write_text("")
    b.pending.clear()
    assert go(b, tmp_path) == 1 and b.submitted == []


def test_trims_only_when_far_off_target():
    hold = {"AAPL": Holding(12, 2_400)}  # target 2,000: 20% over, inside the 25% band
    sells, buys, _ = A.plan_orders(["AAPL"], 1.0, hold, PRICES, cash=0, max_capital=2_000 + 400)
    assert sells == []
    hold = {"AAPL": Holding(20, 4_000)}  # double the target: trim
    sells, _, _ = A.plan_orders(["AAPL"], 1.0, hold, PRICES, cash=0, max_capital=2_000)
    assert sells and sells[0].side == "SELL" and sells[0].qty == 10
