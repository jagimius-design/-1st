from pathlib import Path

from stockanalyzer import autotrade as A
from stockanalyzer.broker import FakeBroker, Holding

PRICES = {"AAPL": 200.0, "MSFT": 400.0, "XOM": 100.0, "KO": 60.0, "JPM": 250.0, "INTC": 50.0,
          "CSPX": 700.0, "IDTL": 3.0, "IB01": 120.0, "VOO": 500.0}
EXCH = {s: "SMART" for s in ["AAPL", "MSFT", "XOM", "KO", "JPM", "INTC"]} | {"CSPX": "LSEETF", "IDTL": "LSEETF", "IB01": "LSEETF"}
INFO = {"picks": ["AAPL", "MSFT", "XOM", "KO", "JPM"], "exposure": 1.0, "profile": "balanced"}


def targets(stock_expo=1.0):
    t = {s: 0.5 * stock_expo / 5 for s in INFO["picks"]}
    t.update({"CSPX": 0.2, "IDTL": 0.1, "IB01": 0.2})
    return t


def go(b, tmp_path, max_capital=20_000, execute=True, live=False, expo=1.0):
    return A.run(b, max_capital, execute, live, Path(tmp_path), force=True,
                 today_signals=(targets(expo), PRICES, EXCH, INFO))


def test_buys_targets_within_budget(tmp_path):
    b = FakeBroker(cash=50_000, prices=PRICES)
    assert go(b, tmp_path, max_capital=20_000) == 0
    assert 18_000 < 50_000 - b.cash <= 20_000          # manages only max_capital, not all cash
    assert {o.symbol for o in b.submitted} == set(targets())
    assert {o.exchange for o in b.submitted if o.symbol == "CSPX"} == {"LSEETF"}


def test_second_run_makes_no_orders(tmp_path):
    b = FakeBroker(cash=20_000, prices=PRICES)
    go(b, tmp_path); n = len(b.submitted)
    go(b, tmp_path)
    assert len(b.submitted) == n


def test_sells_dropped_symbol_but_never_touches_other_holdings(tmp_path):
    b = FakeBroker(cash=1_000, prices=PRICES, qty={"INTC": 40, "VOO": 10})  # VOO is the user's own
    go(b, tmp_path)
    assert b.qty["INTC"] == 0 and b.qty["VOO"] == 10
    assert not any(o.symbol == "VOO" for o in b.submitted)


def test_never_spends_more_than_cash(tmp_path):
    b = FakeBroker(cash=3_000, prices=PRICES)
    go(b, tmp_path, max_capital=20_000)
    assert b.cash >= 0


def test_lower_stock_exposure_buys_less(tmp_path):
    full, half = FakeBroker(cash=20_000, prices=PRICES), FakeBroker(cash=20_000, prices=PRICES)
    go(full, tmp_path); go(half, tmp_path, expo=0.5)
    assert half.cash > full.cash + 3_000


def test_dry_run_sends_nothing(tmp_path):
    b = FakeBroker(cash=20_000, prices=PRICES)
    go(b, tmp_path, execute=False)
    assert b.submitted == []


def test_refuses_live_account_without_flag(tmp_path):
    b = FakeBroker(cash=20_000, prices=PRICES, is_paper=False, account="U1234567")
    assert go(b, tmp_path) == 2 and b.submitted == []
    assert go(b, tmp_path, live=True) == 0 and b.submitted


def test_stop_file_and_open_orders_block_trading(tmp_path):
    b = FakeBroker(cash=20_000, prices=PRICES, pending={"CSPX"})
    assert go(b, tmp_path) == 3 and b.submitted == []
    (tmp_path / "STOP").write_text("")
    b.pending.clear()
    assert go(b, tmp_path) == 1 and b.submitted == []


def test_trims_only_when_far_off_target():
    m = {"AAPL"}
    s, _, _ = A.plan_orders({"AAPL": 1.0}, {"AAPL": Holding(12, 2_400)}, PRICES, 0, 2_000, m)
    assert s == []                                       # 20% over target: inside the band
    s, _, _ = A.plan_orders({"AAPL": 1.0}, {"AAPL": Holding(20, 4_000)}, PRICES, 0, 2_000, m)
    assert s and s[0].side == "SELL" and s[0].qty == 10  # double: trim back


def test_eu_listings_map_every_fund():
    lst = A.listings("eu")
    assert {lst[f][0] for f in ["SPY", "TLT", "SHY"]} == {"CSPX", "IDTL", "IB01"}
    assert all(lst[f][1] == "LSEETF" for f in ["SPY", "EFA", "IWM", "IEF", "TLT", "GLD", "SHY"])
