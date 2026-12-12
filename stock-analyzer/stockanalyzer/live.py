"""Live paper trading with virtual money, run on a schedule while the US market is open.

Each run:
  1. checks the New York clock and that the market traded today (holidays are skipped);
  2. downloads recent prices (the last row is today's live price);
  3. on the first run of a new month picks new stocks; on the first run of each day re-checks
     how much to invest given volatility;
  4. trades (virtually) only when holdings differ from the target by more than a small band,
     so it does not churn;
  5. saves the account, the trade log, a value history and a readable report.

Usage:  python -m stockanalyzer.live --dir paper [--cash 10000] [--force]
"""
from __future__ import annotations

import argparse
import json
from datetime import datetime, time
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd

from . import strategy as S
from .portfolio import Portfolio, Trade

NY = ZoneInfo("America/New_York")
BAND = 0.25  # trade a holding only if it is off its target value by more than 25% of that target


def market_open_now(now: datetime) -> bool:
    return now.weekday() < 5 and time(9, 35) <= now.time() <= time(16, 0)


def download(tickers: list[str], tries: int = 3) -> pd.DataFrame:
    import time as _t
    import yfinance as yf
    for i in range(tries):
        d = yf.download(tickers, period="2y", interval="1d", auto_adjust=True, progress=False, group_by="column")
        closes = d["Close"].dropna(how="all") if d is not None and not d.empty else pd.DataFrame()
        # Need the benchmark and most of the universe, or the run would trade on partial data.
        if not closes.empty and closes.iloc[-1].notna().mean() > 0.9:
            return closes
        _t.sleep(20 * (i + 1))
    raise RuntimeError("Price download failed or incomplete; no trades made this run.")


def load_state(path: Path, cash: float) -> dict:
    if path.exists():
        return json.loads(path.read_text())
    return {"account": None, "start_cash": cash, "spy_start": None, "picks": [], "pick_month": None,
            "last_check": None, "started": None}


def run(folder: Path, cash: float = 10_000, force: bool = False) -> str:
    folder.mkdir(parents=True, exist_ok=True)
    now = datetime.now(NY)
    if not force and not market_open_now(now):
        return f"{now:%Y-%m-%d %H:%M} New York: market closed, nothing to do."

    closes = download(S.UNIVERSE + [S.BENCHMARK])
    last_day = closes.index[-1].date()
    if not force and last_day != now.date():
        return f"No prices for today ({now:%Y-%m-%d}); market holiday. Nothing to do."

    state_path = folder / "state.json"
    st = load_state(state_path, cash)
    pf = Portfolio(cash=st["start_cash"]) if st["account"] is None else Portfolio.load_dict(st["account"])
    prices = closes.iloc[-1].dropna().to_dict()
    today = pd.Timestamp(now.date())
    if st["started"] is None:
        st["started"], st["spy_start"] = str(now.date()), prices[S.BENCHMARK]

    log = []
    n_before = len(pf.trades)
    month = str(today.to_period("M"))
    day = str(now.date())
    if st["pick_month"] != month:
        hist = S.completed_months(closes[S.UNIVERSE], today)
        st["picks"], st["pick_month"] = S.pick_stocks(hist), month
        log.append(f"New month: picked {', '.join(st['picks'])}")

    if st["last_check"] != day or log:
        st["last_check"] = day
        expo = S.exposure(closes[S.UNIVERSE].iloc[:-1], st["picks"])  # completed days only
        total = pf.value({t: prices[t] for t in pf.positions})
        target_each = total * expo / max(len(st["picks"]), 1)
        log.append(f"Exposure target {expo:.0%} of {total:,.2f}")
        stamp = f"{day} {now:%H:%M}"
        # Sell what is no longer picked, then trim/top up toward target.
        for t in list(pf.positions):
            if t not in st["picks"]:
                tr = pf.sell(stamp, t, prices[t]); log.append(_fmt(tr))
        for t in st["picks"]:
            if t not in prices:
                continue
            have = pf.positions.get(t, 0) * prices[t]
            if have > target_each * (1 + BAND):
                sh = int((have - target_each) // prices[t])
                if sh > 0:
                    log.append(_fmt(pf.sell(stamp, t, prices[t], shares=sh)))
        for t in st["picks"]:
            if t not in prices:
                continue
            have = pf.positions.get(t, 0) * prices[t]
            if have < target_each * (1 - BAND):
                tr = pf.buy(stamp, t, prices[t], amount=target_each - have)
                if tr:
                    log.append(_fmt(tr))

    held_prices = {t: prices[t] for t in pf.positions}
    value = pf.value(held_prices)
    spy_ret = prices[S.BENCHMARK] / st["spy_start"] - 1
    st["account"] = pf.to_dict()
    state_path.write_text(json.dumps(st, indent=1))

    _append_csv(folder / "trades.csv", pf.trades[n_before:],
                "date,ticker,side,shares,price,fee,pnl", lambda t: f"{t.date},{t.ticker},{t.side},{t.shares:.0f},{t.price:.4f},{t.fee:.2f},{t.pnl:.2f}")
    _append_csv(folder / "value.csv", [None], "time,value,spy_return",
                lambda _: f"{now:%Y-%m-%d %H:%M},{value:.2f},{spy_ret:.6f}")
    _write_report(folder / "README.md", st, pf, held_prices, value, spy_ret, now)
    return "\n".join([f"{now:%Y-%m-%d %H:%M} New York. Value {value:,.2f}"] + [l for l in log if l])


def _fmt(tr: Trade | None) -> str:
    if tr is None:
        return ""
    s = f"{tr.side} {tr.shares:.0f} {tr.ticker} @ {tr.price:,.2f}"
    return s + (f" P&L {tr.pnl:+,.2f}" if tr.side == "SELL" else "")


def _append_csv(path: Path, rows, header: str, fmt) -> None:
    if not rows:
        return
    new = not path.exists()
    with path.open("a") as f:
        if new:
            f.write(header + "\n")
        for r in rows:
            f.write(fmt(r) + "\n")


def _write_report(path: Path, st, pf: Portfolio, prices, value, spy_ret, now) -> None:
    ret = value / pf.starting_cash - 1
    lines = [
        "# Paper trading account (virtual money)",
        "",
        f"Updated {now:%Y-%m-%d %H:%M} New York time. Started {st['started']} with {pf.starting_cash:,.2f}.",
        "",
        f"| | Strategy | S&P 500 (SPY) |",
        f"|---|---:|---:|",
        f"| Return since start | {ret:+.2%} | {spy_ret:+.2%} |",
        "",
        f"**Value:** {value:,.2f}  ·  **Cash:** {pf.cash:,.2f}  ·  **Picks this month:** {', '.join(st['picks'])}",
        "",
        "| Stock | Shares | Value | Unrealised |",
        "|---|---:|---:|---:|",
    ]
    for t, sh in sorted(pf.positions.items()):
        mv = sh * prices[t]
        lines.append(f"| {t} | {sh:.0f} | {mv:,.2f} | {mv - pf.cost_basis[t]:+,.2f} |")
    lines += ["", "## Last 15 trades", "", "| Time | Side | Shares | Stock | Price | Profit |", "|---|---|---:|---|---:|---:|"]
    for tr in pf.trades[-15:][::-1]:
        lines.append(f"| {tr.date} | {tr.side} | {tr.shares:.0f} | {tr.ticker} | {tr.price:,.2f} | {tr.pnl:+,.2f} |" if tr.side == "SELL"
                     else f"| {tr.date} | {tr.side} | {tr.shares:.0f} | {tr.ticker} | {tr.price:,.2f} | |")
    lines += ["", "Strategy: momentum with volatility targeting (see research/RESULTS.md). Educational, not financial advice."]
    path.write_text("\n".join(lines) + "\n")


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--dir", default="paper")
    ap.add_argument("--cash", type=float, default=10_000)
    ap.add_argument("--force", action="store_true", help="run even when the market is closed (testing)")
    a = ap.parse_args(argv)
    print(run(Path(a.dir), a.cash, a.force))


if __name__ == "__main__":
    main()
