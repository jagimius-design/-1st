"""Brokers the auto-trader can use: Interactive Brokers (through TWS or IB Gateway) and a fake one for tests.

IBKR's API talks to the TWS or IB Gateway app, which must be running and logged in on the same
machine (or one you can reach). Default ports: Gateway paper 4002, live 4001; TWS paper 7497, live 7496.
In TWS/Gateway: Configure > Settings > API > Settings: tick "Enable ActiveX and Socket Clients",
untick "Read-Only API", and keep "Allow connections from localhost only" ticked.
"""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Holding:
    qty: float
    value: float  # market value in the stock's currency (USD here)


@dataclass
class Order:
    symbol: str
    side: str  # "BUY" or "SELL"
    qty: int
    exchange: str = "SMART"  # "SMART" for US stocks; e.g. "LSEETF" for London-listed funds


class IBKRBroker:
    def __init__(self, host: str = "127.0.0.1", port: int = 4002, client_id: int = 17, account: str = ""):
        from ib_async import IB
        self.ib = IB()
        self.ib.connect(host, port, clientId=client_id, timeout=15, account=account)
        accts = self.ib.managedAccounts()
        if not accts:
            raise RuntimeError("Connected, but IBKR reported no accounts.")
        self.account = account or accts[0]
        self._contracts = {}
        self.ib.sleep(2)  # let account values and portfolio arrive

    @property
    def is_paper(self) -> bool:
        return self.account.upper().startswith("DU")  # IBKR paper accounts are DU..., live are U...

    def usd_cash(self) -> float:
        """USD cash in the account (stocks here trade in USD; convert to USD in IBKR first)."""
        for v in self.ib.accountValues(self.account):
            if v.tag == "CashBalance" and v.currency == "USD":
                return float(v.value)
        return 0.0

    def holdings(self) -> dict[str, Holding]:
        out = {}
        for p in self.ib.portfolio(self.account):
            c = p.contract
            if c.secType == "STK" and c.currency == "USD" and p.position:
                out[c.symbol] = Holding(float(p.position), float(p.marketValue))
        return out

    def open_order_symbols(self) -> set[str]:
        return {t.contract.symbol for t in self.ib.reqAllOpenOrders() if not t.isDone()}

    def _contract(self, o: Order):
        from ib_async import Stock
        key = (o.symbol, o.exchange)
        if key not in self._contracts:
            found = self.ib.qualifyContracts(Stock(o.symbol, o.exchange, "USD"))
            if not found or found[0] is None:
                raise RuntimeError(f"IBKR does not recognise {o.symbol} on {o.exchange} in USD. Nothing was sent.")
            self._contracts[key] = found[0]
        return self._contracts[key]

    def check_contracts(self, orders: list[Order]) -> None:
        """Fail before any order is sent if a symbol is unknown to IBKR."""
        for o in orders:
            self._contract(o)

    def submit(self, orders: list[Order], max_wait: float = 120) -> list[str]:
        """Place market DAY orders and wait for them to finish. Returns a line per order."""
        from ib_async import MarketOrder
        self.check_contracts(orders)
        trades = []
        for o in orders:
            order = MarketOrder(o.side, o.qty, tif="DAY", account=self.account)
            trades.append(self.ib.placeOrder(self._contract(o), order))
        waited = 0.0
        while waited < max_wait and not all(t.isDone() for t in trades):
            self.ib.sleep(1)
            waited += 1
        lines = []
        for t in trades:
            s = t.orderStatus
            lines.append(f"{t.order.action} {t.order.totalQuantity:g} {t.contract.symbol}: {s.status}, "
                         f"filled {s.filled:g} @ {s.avgFillPrice:.2f}")
        return lines

    def close(self) -> None:
        self.ib.disconnect()


@dataclass
class FakeBroker:
    """In-memory broker for tests and offline dry runs. Fills instantly at the given prices."""
    cash: float
    prices: dict[str, float]
    qty: dict[str, float] = field(default_factory=dict)
    is_paper: bool = True
    account: str = "DU0000000"
    pending: set[str] = field(default_factory=set)
    submitted: list[Order] = field(default_factory=list)

    def usd_cash(self): return self.cash
    def holdings(self): return {s: Holding(q, q * self.prices[s]) for s, q in self.qty.items() if q}
    def open_order_symbols(self): return set(self.pending)
    def check_contracts(self, orders): pass

    def submit(self, orders, max_wait=0):
        for o in orders:
            self.submitted.append(o)
            sign = 1 if o.side == "BUY" else -1
            self.qty[o.symbol] = self.qty.get(o.symbol, 0) + sign * o.qty
            self.cash -= sign * o.qty * self.prices[o.symbol]
        return [f"{o.side} {o.qty} {o.symbol}: Filled" for o in orders]

    def close(self): pass
