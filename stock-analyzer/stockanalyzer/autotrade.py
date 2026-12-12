"""Trade the momentum strategy in a real broker account (Interactive Brokers).

Run once per trading day, about 30 minutes after the US market opens. Each run:
  1. checks the New York clock and that the market traded today;
  2. works out this month's picks and today's exposure (stockanalyzer/strategy.py);
  3. compares them with what the account holds and plans whole-share market orders;
  4. prints the plan, and only sends it when --execute is given.

Safety rules:
  * Without --execute nothing is sent (dry run).
  * A live (non-paper) account is refused unless --live is also given.
  * Only the strategy's own stocks (strategy.UNIVERSE) are ever bought or sold; anything else
    in the account is left alone.
  * It never manages more than --max-capital US dollars, and never buys with money it does not have.
  * A file named STOP next to the log, or open orders on its stocks, stops the run.

Usage:
  python -m stockanalyzer.autotrade --port 4002 --max-capital 2000            # paper, dry run
  python -m stockanalyzer.autotrade --port 4002 --max-capital 2000 --execute  # paper, trades
  python -m stockanalyzer.autotrade --port 4001 --max-capital 2000 --execute --live
"""
from __future__ import annotations

import argparse
import sys
from datetime import datetime, time
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd

from . import strategy as S
from .broker import Holding, Order

NY = ZoneInfo("America/New_York")
BAND = 0.25        # leave a holding alone while it is within 25% of its target value
MIN_ORDER = 25.0   # dollars; smaller adjustments are not worth the fee
CASH_BUFFER = 0.98  # spend at most 98% of available cash (prices move between plan and fill)


def plan_orders(picks: list[str], exposure: float, holdings: dict[str, Holding], prices: dict[str, float],
                cash: float, max_capital: float) -> tuple[list[Order], list[Order], dict]:
    """Return (sells, buys, info). Pure function: easy to test, no broker needed."""
    managed = {s: h for s, h in holdings.items() if s in S.UNIVERSE}
    managed_value = sum(h.value for h in managed.values())
    budget = min(max_capital, cash + managed_value)
    target = budget * exposure / len(picks) if picks else 0.0

    sells, buys = [], []
    for s, h in managed.items():
        if s not in picks:
            sells.append(Order(s, "SELL", int(h.qty)))
    for s in picks:
        price = prices.get(s)
        if not price:
            continue
        have = managed[s].value if s in managed else 0.0
        diff = target - have
        if diff < 0 and have > target * (1 + BAND):
            q = int(-diff // price)
            if q > 0 and q * price >= MIN_ORDER:
                sells.append(Order(s, "SELL", min(q, int(managed[s].qty))))
        elif diff > 0 and have < target * (1 - BAND):
            q = int(diff // price)
            if q > 0 and q * price >= MIN_ORDER:
                buys.append(Order(s, "BUY", q))

    # Never spend more than the cash we will have after the sells.
    proceeds = sum(o.qty * prices.get(o.symbol, 0) for o in sells)
    spendable = (cash + proceeds) * CASH_BUFFER
    spend = sum(o.qty * prices[o.symbol] for o in buys)
    if spend > spendable and spend > 0:
        scale = spendable / spend
        buys = [Order(o.symbol, o.side, int(o.qty * scale)) for o in buys]
        buys = [o for o in buys if o.qty > 0 and o.qty * prices[o.symbol] >= MIN_ORDER]

    sells = [o for o in sells if o.qty > 0]
    too_small = [s for s in picks if prices.get(s, 0) > target > 0]
    info = {"budget": budget, "target_each": target, "managed_value": managed_value, "too_small": too_small}
    return sells, buys, info


def market_open_now(now: datetime) -> bool:
    return now.weekday() < 5 and time(9, 45) <= now.time() <= time(15, 45)


def signals(today: pd.Timestamp) -> tuple[list[str], float, dict[str, float]]:
    from .live import download
    closes = download(S.UNIVERSE + [S.BENCHMARK])
    if closes.index[-1].date() != today.date():
        raise RuntimeError(f"No prices for {today.date()} yet (market holiday or data delay).")
    picks = S.pick_stocks(S.completed_months(closes[S.UNIVERSE], today))
    expo = S.exposure(closes[S.UNIVERSE].iloc[:-1], picks)  # completed days only
    prices = closes.iloc[-1].dropna().to_dict()             # today's live prices
    return picks, expo, prices


def run(broker, max_capital: float, execute: bool, live: bool, log_dir: Path, force: bool = False,
        today_signals=None) -> int:
    now = datetime.now(NY)
    say = print
    if (log_dir / "STOP").exists():
        say(f"STOP file found in {log_dir}: no trading.")
        return 1
    if not broker.is_paper and not live:
        say(f"Account {broker.account} is a LIVE account. Refusing: add --live to trade real money.")
        return 2
    if not force and not market_open_now(now):
        say(f"{now:%a %Y-%m-%d %H:%M} New York: outside trading window (9:45-15:45 on weekdays). Nothing to do.")
        return 0

    picks, expo, prices = today_signals or signals(pd.Timestamp(now.date()))
    holdings, cash = broker.holdings(), broker.usd_cash()
    busy = broker.open_order_symbols() & set(S.UNIVERSE)
    if busy:
        say(f"Open orders already exist for {', '.join(sorted(busy))}; not adding more. Check them in IBKR.")
        return 3

    sells, buys, info = plan_orders(picks, expo, holdings, prices, cash, max_capital)
    mode = "PAPER" if broker.is_paper else "LIVE"
    say(f"{now:%Y-%m-%d %H:%M} New York | {mode} account {broker.account}")
    say(f"Picks: {', '.join(picks)} | invest {expo:.0%} of budget {info['budget']:,.2f} USD "
        f"-> {info['target_each']:,.2f} each | USD cash {cash:,.2f}")
    if info["too_small"]:
        say(f"Note: one share of {', '.join(info['too_small'])} costs more than the target per stock; "
            "raise --max-capital to hold them.")
    if not sells and not buys:
        say("Holdings are on target: no orders.")
        _log(log_dir, now, mode, ["no orders"])
        return 0
    for o in sells + buys:
        say(f"  plan: {o.side} {o.qty} {o.symbol} (~{o.qty * prices.get(o.symbol, 0):,.2f} USD)")
    if not execute:
        say("Dry run: nothing sent. Add --execute to place these orders.")
        return 0

    lines = []
    if sells:
        lines += broker.submit(sells)      # sells first, to free cash
    if buys:
        cash_after = broker.usd_cash()
        _, buys, _ = plan_orders(picks, expo, broker.holdings(), prices, cash_after, max_capital)
        if buys:
            lines += broker.submit(buys)
    for l in lines:
        say("  " + l)
    _log(log_dir, now, mode, lines)
    return 0


def _log(log_dir: Path, now: datetime, mode: str, lines: list[str]) -> None:
    log_dir.mkdir(parents=True, exist_ok=True)
    with (log_dir / "autotrade_log.txt").open("a") as f:
        for l in lines:
            f.write(f"{now:%Y-%m-%d %H:%M} {mode} {l}\n")


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description="Trade the momentum strategy in Interactive Brokers.")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=4002, help="Gateway paper 4002 / live 4001; TWS paper 7497 / live 7496")
    ap.add_argument("--client-id", type=int, default=17)
    ap.add_argument("--account", default="", help="account id, if the login has several")
    ap.add_argument("--max-capital", type=float, required=True, help="most US dollars the strategy may manage")
    ap.add_argument("--execute", action="store_true", help="actually send orders (default: dry run)")
    ap.add_argument("--live", action="store_true", help="allow a live (real money) account")
    ap.add_argument("--force", action="store_true", help="ignore the trading-hours check (dry runs only)")
    ap.add_argument("--log-dir", default=str(Path.home() / ".stockanalyzer"))
    a = ap.parse_args(argv)
    if a.force and a.execute:
        ap.error("--force is only allowed for dry runs")

    from .broker import IBKRBroker
    try:
        broker = IBKRBroker(a.host, a.port, a.client_id, a.account)
    except (OSError, TimeoutError) as e:
        sys.exit(f"Could not connect to IBKR at {a.host}:{a.port} ({e}).\n"
                 "Start IB Gateway or TWS, log in, and enable the API (see IBKR.md).")
    try:
        code = run(broker, a.max_capital, a.execute, a.live, Path(a.log_dir), a.force)
    finally:
        broker.close()
    sys.exit(code)


if __name__ == "__main__":
    main()
