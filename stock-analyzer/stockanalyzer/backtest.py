"""Replay history with virtual money and grade the analyzer by the profit it would have made.

Rules that keep the test honest:
  * the decision for day t uses only data up to day t's close;
  * the trade is filled at day t+1's open (you can't trade at a price you used to decide);
  * every trade pays commission and slippage;
  * results are compared with simply buying and holding the same stocks.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from .analyzer import BUY_THRESHOLD, SELL_THRESHOLD, score_series
from .portfolio import Portfolio


@dataclass
class Metrics:
    total_return: float
    cagr: float
    sharpe: float
    max_drawdown: float
    final_value: float

    @staticmethod
    def from_equity(equity: pd.Series) -> "Metrics":
        years = max((equity.index[-1] - equity.index[0]).days / 365.25, 1e-9)
        total = equity.iloc[-1] / equity.iloc[0] - 1
        daily = equity.pct_change().dropna()
        sharpe = float(daily.mean() / daily.std() * np.sqrt(252)) if daily.std() > 0 else 0.0
        drawdown = float((equity / equity.cummax() - 1).min())
        cagr = (1 + total) ** (1 / years) - 1 if total > -1 else -1.0
        return Metrics(float(total), float(cagr), sharpe, drawdown, float(equity.iloc[-1]))


@dataclass
class BacktestResult:
    strategy: Metrics
    buy_hold: Metrics
    equity: pd.Series
    buy_hold_equity: pd.Series
    portfolio: Portfolio
    win_rate: float
    closed_trades: int
    exposure: float  # fraction of days with money invested

    def grade(self) -> tuple[str, str]:
        s, b = self.strategy, self.buy_hold
        points = 0
        points += 2 if s.total_return > b.total_return else 0
        points += 1 if s.total_return > 0 else -1
        points += 1 if s.sharpe > b.sharpe else 0
        points += 1 if s.max_drawdown > b.max_drawdown else 0  # shallower drawdown (less negative)
        points += 1 if self.win_rate >= 0.5 else 0
        if points >= 5:
            return "A", "Beat buy-and-hold with better risk: the analyzer added real value on this data."
        if points >= 4:
            return "B", "Good: profitable and better than buy-and-hold on most measures."
        if points >= 2:
            return "C", "Mixed: some benefit (often lower risk) but not clearly better than just holding."
        if points >= 1:
            return "D", "Weak: made little or no money compared with simply holding."
        return "F", "Lost money and did worse than holding. Don't trust these signals on this data."

    def report(self) -> str:
        s, b = self.strategy, self.buy_hold
        letter, verdict = self.grade()
        rows = [
            ("Final value", f"{s.final_value:,.2f}", f"{b.final_value:,.2f}"),
            ("Total return", f"{s.total_return:+.1%}", f"{b.total_return:+.1%}"),
            ("Annual return (CAGR)", f"{s.cagr:+.1%}", f"{b.cagr:+.1%}"),
            ("Sharpe ratio", f"{s.sharpe:.2f}", f"{b.sharpe:.2f}"),
            ("Max drawdown", f"{s.max_drawdown:.1%}", f"{b.max_drawdown:.1%}"),
        ]
        out = [
            f"Period: {self.equity.index[0].date()} to {self.equity.index[-1].date()}",
            f"Starting virtual cash: {self.portfolio.starting_cash:,.2f}",
            "",
            f"{'':24}{'Analyzer':>14}{'Buy & hold':>14}",
        ]
        out += [f"{name:24}{a:>14}{c:>14}" for name, a, c in rows]
        out += [
            "",
            f"Trades: {len(self.portfolio.trades)}  (closed round trips: {self.closed_trades}, win rate: {self.win_rate:.0%})",
            f"Time invested: {self.exposure:.0%} of days",
            "",
            f"GRADE: {letter}  {verdict}",
        ]
        return "\n".join(out)


def run_backtest(
    data: dict[str, pd.DataFrame],
    cash: float = 10_000.0,
    commission: float = 1.0,
    slippage: float = 0.0005,
    buy_threshold: float = BUY_THRESHOLD,
    sell_threshold: float = SELL_THRESHOLD,
) -> BacktestResult:
    tickers = list(data)
    scores = {t: score_series(df)["score"] for t, df in data.items()}
    # Trade only on dates every ticker has, starting once all have a score.
    dates = sorted(set.intersection(*(set(df.index) for df in data.values())))
    dates = pd.DatetimeIndex(dates)
    first_ok = max(scores[t].first_valid_index() for t in tickers)
    dates = dates[dates >= first_ok]
    if len(dates) < 2:
        raise ValueError("Not enough overlapping history to backtest")

    pf = Portfolio(cash=cash, commission=commission, slippage=slippage)
    slot = 1.0 / len(tickers)  # each ticker may use an equal share of the account
    equity, invested_days, pending = [], 0, {}

    for d in dates:
        opens = {t: float(data[t].at[d, "Open"]) for t in tickers}
        closes = {t: float(data[t].at[d, "Close"]) for t in tickers}
        ds = str(d.date())

        # 1) Execute yesterday's decisions at today's open: sells first to free cash.
        for t, action in pending.items():
            if action == "SELL":
                pf.sell(ds, t, opens[t])
        for t, action in pending.items():
            if action == "BUY":
                target = pf.value(opens) * slot
                pf.buy(ds, t, opens[t], amount=min(target, pf.cash))
        pending = {}

        # 2) After the close, decide tomorrow's trades from today's score.
        for t in tickers:
            sc = scores[t].get(d, np.nan)
            held = pf.positions.get(t, 0) > 0
            if not held and sc >= buy_threshold:
                pending[t] = "BUY"
            elif held and sc <= sell_threshold:
                pending[t] = "SELL"

        equity.append(pf.value(closes))
        invested_days += bool(pf.positions)

    eq = pd.Series(equity, index=dates)

    # Benchmark: split the cash equally and buy each stock on the first day, never sell.
    bh = Portfolio(cash=cash, commission=commission, slippage=slippage)
    d0 = str(dates[0].date())
    for t in tickers:
        bh.buy(d0, t, float(data[t].at[dates[0], "Open"]), amount=cash * slot)
    bh_eq = pd.Series([bh.value({t: float(data[t].at[d, "Close"]) for t in tickers}) for d in dates], index=dates)

    sells = [tr for tr in pf.trades if tr.side == "SELL"]
    win_rate = sum(tr.pnl > 0 for tr in sells) / len(sells) if sells else 0.0

    return BacktestResult(
        strategy=Metrics.from_equity(eq),
        buy_hold=Metrics.from_equity(bh_eq),
        equity=eq,
        buy_hold_equity=bh_eq,
        portfolio=pf,
        win_rate=win_rate,
        closed_trades=len(sells),
        exposure=invested_days / len(dates),
    )
