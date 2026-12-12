"""Command line: analyze a stock, backtest the analyzer with virtual money, or paper trade."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .analyzer import analyze
from .backtest import run_backtest
from .data import load_prices
from .portfolio import Portfolio

DISCLAIMER = "Educational tool only, not financial advice. Past performance does not predict future results."


def _data_args(p: argparse.ArgumentParser) -> None:
    p.add_argument("--source", choices=["yahoo", "csv", "synthetic"], default="yahoo",
                   help="where prices come from (default: yahoo; synthetic = fake offline data for testing)")
    p.add_argument("--period", default="5y", help="Yahoo history length, e.g. 2y, 5y, 10y, max")
    p.add_argument("--csv-dir", default=".", help="folder with <TICKER>.csv files for --source csv")


def _load(args, ticker):
    return load_prices(ticker, source=args.source, period=args.period, csv_dir=args.csv_dir)


def cmd_analyze(args) -> None:
    for t in args.tickers:
        print(analyze(t, _load(args, t)).report())
        print()
    print(DISCLAIMER)


def cmd_backtest(args) -> None:
    data = {t.upper(): _load(args, t) for t in args.tickers}
    if args.source == "synthetic":
        print("NOTE: synthetic (fake) prices. Use --source yahoo for real stocks.\n")
    res = run_backtest(data, cash=args.cash, commission=args.commission, slippage=args.slippage)
    print(f"Backtest of {', '.join(data)}")
    print(res.report())
    if args.trades:
        print("\nTrade log:")
        for tr in res.portfolio.trades:
            pnl = f"  P&L {tr.pnl:+,.2f}" if tr.side == "SELL" else ""
            print(f"  {tr.date} {tr.side:4} {tr.shares:>8.0f} {tr.ticker:6} @ {tr.price:,.2f}{pnl}")
    if args.chart:
        _chart(res, args.chart)
    print("\n" + DISCLAIMER)


def _chart(res, path: str) -> None:
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        print("matplotlib not installed; skipping chart")
        return
    fig, ax = plt.subplots(figsize=(10, 5))
    ax.plot(res.equity.index, res.equity.values, label="Analyzer strategy", color="#2563eb")
    ax.plot(res.buy_hold_equity.index, res.buy_hold_equity.values, label="Buy & hold", color="#9ca3af")
    ax.set_title(f"Virtual portfolio value  (grade {res.grade()[0]})")
    ax.set_ylabel("Value")
    ax.grid(alpha=0.3)
    ax.legend()
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    print(f"\nChart saved to {path}")


def cmd_paper(args) -> None:
    path = Path(args.account)
    if args.action == "new":
        Portfolio(cash=args.cash).save(path)
        print(f"New paper account with {args.cash:,.2f} virtual cash: {path}")
        return
    if not path.exists():
        sys.exit(f"No paper account at {path}. Create one: paper new --cash 10000")
    pf = Portfolio.load(path)

    if args.action in ("buy", "sell"):
        t = args.ticker.upper()
        df = _load(args, t)
        price, date = float(df["Close"].iloc[-1]), str(df.index[-1].date())
        if args.action == "buy":
            tr = pf.buy(date, t, price, shares=args.shares) if args.shares else pf.buy(date, t, price, amount=args.amount)
        else:
            tr = pf.sell(date, t, price, shares=args.shares)
        if tr is None:
            sys.exit("Trade not possible (not enough cash or shares).")
        print(f"{tr.side} {tr.shares:.0f} {t} @ {tr.price:,.2f}" + (f"  P&L {tr.pnl:+,.2f}" if tr.side == "SELL" else ""))
        pf.save(path)

    elif args.action == "auto":
        # Let the analyzer decide for each ticker, using the latest close.
        budget = args.amount or pf.cash / max(len(args.tickers), 1)  # equal share per ticker
        for t in (x.upper() for x in args.tickers):
            df = _load(args, t)
            v = analyze(t, df)
            held = pf.positions.get(t, 0) > 0
            if v.recommendation == "BUY" and not held:
                tr = pf.buy(v.date, t, v.price, amount=budget)
                print(f"{t}: score {v.score:+.2f} -> BUY " + (f"{tr.shares:.0f} @ {tr.price:,.2f}" if tr else "(not enough cash)"))
            elif v.recommendation.startswith("SELL") and held:
                tr = pf.sell(v.date, t, v.price)
                print(f"{t}: score {v.score:+.2f} -> SELL {tr.shares:.0f} @ {tr.price:,.2f}  P&L {tr.pnl:+,.2f}")
            else:
                print(f"{t}: score {v.score:+.2f} -> {v.recommendation} (no trade)")
        pf.save(path)

    # status (always shown)
    prices = {t: float(_load(args, t)["Close"].iloc[-1]) for t in pf.positions}
    total = pf.value(prices)
    print(f"\nCash: {pf.cash:,.2f}")
    for t, sh in pf.positions.items():
        mv = sh * prices[t]
        print(f"  {t:6} {sh:>8.0f} sh  value {mv:>12,.2f}  unrealised {mv - pf.cost_basis[t]:+,.2f}")
    realised = sum(tr.pnl for tr in pf.trades if tr.side == "SELL")
    print(f"Total value: {total:,.2f}  ({total / pf.starting_cash - 1:+.2%} since start)  realised P&L {realised:+,.2f}")


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(prog="stockanalyzer", description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("analyze", help="score stocks today: BUY / HOLD / SELL with reasons")
    p.add_argument("tickers", nargs="+")
    _data_args(p)
    p.set_defaults(func=cmd_analyze)

    p = sub.add_parser("backtest", help="trade history with virtual money and grade the analyzer")
    p.add_argument("tickers", nargs="+")
    p.add_argument("--cash", type=float, default=10_000)
    p.add_argument("--commission", type=float, default=1.0, help="flat fee per trade")
    p.add_argument("--slippage", type=float, default=0.0005, help="fraction, 0.0005 = 0.05%%")
    p.add_argument("--trades", action="store_true", help="print every trade")
    p.add_argument("--chart", metavar="PNG", help="save an equity curve chart (needs matplotlib)")
    _data_args(p)
    p.set_defaults(func=cmd_backtest)

    p = sub.add_parser("paper", help="persistent virtual account: new | status | buy | sell | auto")
    p.add_argument("action", choices=["new", "status", "buy", "sell", "auto"])
    p.add_argument("ticker", nargs="?", help="ticker for buy/sell")
    p.add_argument("--tickers", nargs="+", default=[], help="tickers for auto")
    p.add_argument("--shares", type=float)
    p.add_argument("--amount", type=float, help="cash to spend on a buy")
    p.add_argument("--cash", type=float, default=10_000, help="starting cash for 'new'")
    p.add_argument("--account", default="paper_account.json")
    _data_args(p)
    p.set_defaults(func=cmd_paper)

    args = ap.parse_args(argv)
    if getattr(args, "action", None) in ("buy", "sell") and not args.ticker:
        ap.error("buy/sell need a ticker")
    args.func(args)


if __name__ == "__main__":
    main()
