"""Trade the strategy in a real broker account (Interactive Brokers).

Run once per trading day, shortly after the US market opens (see IBKR.md). Each run:
  1. checks the New York clock and that the market traded today;
  2. works out today's target weights (stockanalyzer/strategy.py, Balanced profile by default);
  3. compares them with what the account holds and plans whole-share market orders;
  4. prints the plan, and only sends it when --execute is given.

Safety rules:
  * Without --execute nothing is sent (dry run).
  * A live (non-paper) account is refused unless --live is also given.
  * Only the strategy's own symbols are ever bought or sold; anything else in the account is left alone.
  * It never manages more than --max-capital US dollars, and never buys with money it does not have.
  * Every contract is checked with IBKR before any order is placed.
  * A file named STOP in the log folder, or open orders on its symbols, stops the run.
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
BAND = 0.25         # leave a holding alone while it is within 25% of its target value
MIN_ORDER = 25.0    # dollars; smaller adjustments are not worth the fee
CASH_BUFFER = 0.98  # spend at most 98% of available cash (prices move between plan and fill)
WINDOW = {"us": (time(9, 45), time(15, 45)),
          "eu": (time(9, 45), time(11, 15))}  # London-listed funds stop trading at 11:30 New York time


def listings(region: str) -> dict[str, tuple[str, str, str]]:
    """signal symbol -> (IBKR symbol, IBKR exchange, Yahoo symbol) for everything the strategy can hold."""
    out = {s: (s, "SMART", s) for s in S.UNIVERSE}
    out.update(S.FUND_LISTINGS[region])
    return out


def plan_orders(targets: dict[str, float], holdings: dict[str, Holding], prices: dict[str, float],
                cash: float, max_capital: float, managed: set[str],
                exchanges: dict[str, str] | None = None) -> tuple[list[Order], list[Order], dict]:
    """Return (sells, buys, info). `targets` maps symbol -> share of the budget. Pure function."""
    ex = exchanges or {}
    mine = {s: h for s, h in holdings.items() if s in managed}
    budget = min(max_capital, cash + sum(h.value for h in mine.values()))
    want = {s: budget * w for s, w in targets.items() if w > 0}

    sells, buys = [], []
    for s, h in mine.items():
        if s not in want and h.qty > 0:
            sells.append(Order(s, "SELL", int(h.qty), ex.get(s, "SMART")))
    for s, tv in want.items():
        price = prices.get(s)
        if not price or price != price:
            continue
        have = mine[s].value if s in mine else 0.0
        if have > tv * (1 + BAND):
            q = min(int((have - tv) // price), int(mine[s].qty))
            if q > 0 and q * price >= MIN_ORDER:
                sells.append(Order(s, "SELL", q, ex.get(s, "SMART")))
        elif have < tv * (1 - BAND):
            q = int((tv - have) // price)
            if q > 0 and q * price >= MIN_ORDER:
                buys.append(Order(s, "BUY", q, ex.get(s, "SMART")))

    proceeds = sum(o.qty * prices.get(o.symbol, 0) for o in sells)
    spendable = (cash + proceeds) * CASH_BUFFER
    spend = sum(o.qty * prices[o.symbol] for o in buys)
    if spend > spendable and spend > 0:
        scale = max(spendable, 0) / spend
        buys = [Order(o.symbol, o.side, int(o.qty * scale), o.exchange) for o in buys]
        buys = [o for o in buys if o.qty > 0 and o.qty * prices[o.symbol] >= MIN_ORDER]

    too_small = [s for s, tv in want.items() if prices.get(s, 0) > tv]
    return sells, buys, {"budget": budget, "want": want, "too_small": too_small}


def market_open_now(now: datetime, region: str = "us") -> bool:
    start, end = WINDOW[region]
    return now.weekday() < 5 and start <= now.time() <= end


def signals(today: pd.Timestamp, profile: str, region: str):
    """Target weights by IBKR symbol, today's prices by IBKR symbol, exchanges, and info."""
    from .live import download
    lst = listings(region)
    closes = download(sorted({y for _, _, y in lst.values()} | set(S.SIGNAL_SYMBOLS)))
    if closes.index[-1].date() != today.date():
        raise RuntimeError(f"No prices for {today.date()} yet (market holiday or data delay).")
    w, info = S.target_weights(closes[S.SIGNAL_SYMBOLS], today, profile)
    last = closes.ffill().iloc[-1]
    targets = {lst[s][0]: x for s, x in w.items()}
    prices = {ib: float(last[y]) for ib, _, y in lst.values() if y in last and last[y] == last[y]}
    exchanges = {ib: exch for ib, exch, _ in lst.values()}
    return targets, prices, exchanges, info


def run(broker, max_capital: float, execute: bool, live: bool, log_dir: Path, profile: str = "balanced",
        region: str = "eu", force: bool = False, today_signals=None) -> int:
    now = datetime.now(NY)
    say = print
    if (log_dir / "STOP").exists():
        say(f"STOP file found in {log_dir}: no trading.")
        return 1
    if not broker.is_paper and not live:
        say(f"Account {broker.account} is a LIVE account. Refusing: add --live to trade real money.")
        return 2
    if not force and not market_open_now(now, region):
        s, e = WINDOW[region]
        say(f"{now:%a %Y-%m-%d %H:%M} New York: outside the trading window ({s:%H:%M}-{e:%H:%M} on weekdays). Nothing to do.")
        return 0

    targets, prices, exchanges, info = today_signals or signals(pd.Timestamp(now.date()), profile, region)
    managed = set(exchanges)
    holdings, cash = broker.holdings(), broker.usd_cash()
    busy = broker.open_order_symbols() & managed
    if busy:
        say(f"Open orders already exist for {', '.join(sorted(busy))}; not adding more. Check them in IBKR.")
        return 3

    sells, buys, plan = plan_orders(targets, holdings, prices, cash, max_capital, managed, exchanges)
    mode = "PAPER" if broker.is_paper else "LIVE"
    say(f"{now:%Y-%m-%d %H:%M} New York | {mode} account {broker.account} | profile {info['profile']}")
    say(f"Stocks this month: {', '.join(info['picks'])} (invested {info['exposure']:.0%} of their share)")
    say(f"Budget {plan['budget']:,.2f} USD | USD cash {cash:,.2f}")
    for s, v in sorted(plan["want"].items(), key=lambda kv: -kv[1]):
        have = holdings[s].value if s in holdings else 0.0
        say(f"  target {s:5} {v:>10,.2f}   holding {have:>10,.2f}")
    if plan["too_small"]:
        say(f"Note: one share of {', '.join(plan['too_small'])} costs more than its target; "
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

    broker.check_contracts(sells + buys)  # every symbol must be known to IBKR before anything is sent
    lines = []
    if sells:
        lines += broker.submit(sells)     # sells first, to free cash
    if buys:
        _, buys, _ = plan_orders(targets, broker.holdings(), prices, broker.usd_cash(), max_capital, managed, exchanges)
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
    ap = argparse.ArgumentParser(description="Trade the strategy in Interactive Brokers.")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=4002, help="Gateway paper 4002 / live 4001; TWS paper 7497 / live 7496")
    ap.add_argument("--client-id", type=int, default=17)
    ap.add_argument("--account", default="", help="account id, if the login has several")
    ap.add_argument("--max-capital", type=float, required=True, help="most US dollars the strategy may manage")
    ap.add_argument("--profile", choices=list(S.PROFILES), default="balanced")
    ap.add_argument("--region", choices=list(S.FUND_LISTINGS), default="eu",
                    help="eu: UCITS funds on the London Stock Exchange (EU/UK investors); us: US-listed funds")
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
        code = run(broker, a.max_capital, a.execute, a.live, Path(a.log_dir), a.profile, a.region, a.force)
    finally:
        broker.close()
    sys.exit(code)


if __name__ == "__main__":
    main()
