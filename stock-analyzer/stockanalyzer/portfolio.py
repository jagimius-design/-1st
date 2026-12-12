"""A virtual-money account: cash, positions, commission, slippage and a trade log."""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path


@dataclass
class Trade:
    date: str
    ticker: str
    side: str  # BUY or SELL
    shares: float
    price: float
    fee: float
    pnl: float = 0.0  # realised profit on sells


@dataclass
class Portfolio:
    cash: float
    commission: float = 1.0       # flat fee per trade
    slippage: float = 0.0005      # 0.05% worse fill than the quoted price
    positions: dict[str, float] = field(default_factory=dict)  # ticker -> shares
    cost_basis: dict[str, float] = field(default_factory=dict)  # ticker -> total cost paid
    trades: list[Trade] = field(default_factory=list)
    starting_cash: float = 0.0

    def __post_init__(self):
        if not self.starting_cash:
            self.starting_cash = self.cash

    def buy(self, date: str, ticker: str, price: float, amount: float | None = None, shares: float | None = None) -> Trade | None:
        """Buy by cash amount or by share count. Whole shares only. Returns None if unaffordable."""
        fill = price * (1 + self.slippage)
        if shares is None:
            budget = min(amount if amount is not None else self.cash, self.cash) - self.commission
            shares = float(int(budget // fill)) if budget > 0 else 0.0
        cost = shares * fill + self.commission
        if shares <= 0 or cost > self.cash + 1e-9:
            return None
        self.cash -= cost
        self.positions[ticker] = self.positions.get(ticker, 0.0) + shares
        self.cost_basis[ticker] = self.cost_basis.get(ticker, 0.0) + cost
        t = Trade(date, ticker, "BUY", shares, fill, self.commission)
        self.trades.append(t)
        return t

    def sell(self, date: str, ticker: str, price: float, shares: float | None = None) -> Trade | None:
        held = self.positions.get(ticker, 0.0)
        shares = held if shares is None else min(shares, held)
        if shares <= 0:
            return None
        fill = price * (1 - self.slippage)
        proceeds = shares * fill - self.commission
        basis = self.cost_basis[ticker] * shares / held
        self.cash += proceeds
        self.positions[ticker] = held - shares
        self.cost_basis[ticker] -= basis
        if self.positions[ticker] <= 0:
            del self.positions[ticker]
            del self.cost_basis[ticker]
        t = Trade(date, ticker, "SELL", shares, fill, self.commission, pnl=proceeds - basis)
        self.trades.append(t)
        return t

    def value(self, prices: dict[str, float]) -> float:
        return self.cash + sum(sh * prices[t] for t, sh in self.positions.items())

    # --- persistence for paper trading ---
    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def load_dict(cls, data: dict) -> "Portfolio":
        data = dict(data, trades=[Trade(**t) for t in data["trades"]])
        return cls(**data)

    def save(self, path: str | Path) -> None:
        Path(path).write_text(json.dumps(self.to_dict(), indent=2))

    @classmethod
    def load(cls, path: str | Path) -> "Portfolio":
        return cls.load_dict(json.loads(Path(path).read_text()))
