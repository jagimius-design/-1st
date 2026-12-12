# Stock Analyzer

Says whether a stock looks worth buying, then **tests itself with virtual money**: it replays
past prices, makes the trades its own advice would have made, and grades itself on the profit
compared with simply buying and holding.

> Educational tool only, not financial advice. A strategy that did well in the past can still lose money.

## Setup

```bash
pip install -r requirements.txt
```

## 1. Analyze: is it worth buying today?

```bash
python -m stockanalyzer analyze AAPL MSFT
```

Each stock gets a score from -1 to +1 built from six signals:

| Signal | Bullish when | Weight |
|---|---|---|
| Trend | price above its 50-day average | 25% |
| Golden cross | 50-day average above the 200-day | 20% |
| Momentum | 6-month return positive | 20% |
| MACD | MACD histogram positive | 15% |
| RSI | RSI low (oversold), bearish when above 70 | 10% |
| Volatility | volatility calmer than usual | 10% |

Score >= +0.30 → **BUY**, <= -0.10 → **SELL / AVOID**, otherwise **HOLD / WAIT**.
Weights and thresholds are at the top of `stockanalyzer/analyzer.py`.

## 2. Backtest: how good is the analyzer?

```bash
python -m stockanalyzer backtest AAPL MSFT NVDA --cash 10000 --period 10y --trades --chart result.png
```

You start with virtual cash. Each day after the close the analyzer scores every stock; a BUY
signal buys at the **next day's open** (an equal share of the account per stock), a SELL signal
sells. Every trade pays a commission (`--commission`, default 1) and slippage (`--slippage`,
default 0.05%). The decision never uses prices from the future (a test checks this).

The report compares the analyzer with buy-and-hold on final value, total and annual return,
Sharpe ratio (return per unit of risk) and max drawdown (worst fall from a peak), shows the win
rate of closed trades, and gives a **grade from A to F**.

## 3. Paper trading: a virtual account you keep using

```bash
python -m stockanalyzer paper new --cash 10000
python -m stockanalyzer paper buy AAPL --shares 5
python -m stockanalyzer paper sell AAPL
python -m stockanalyzer paper auto --tickers AAPL MSFT NVDA   # let the analyzer trade
python -m stockanalyzer paper status
```

The account is saved in `paper_account.json` (`--account` to change). Run `paper auto` each day
or week to see how the advice does going forward on prices it has never seen, which is the
honest test.

## 4. The researched strategy, trading live with virtual money

`research/RESULTS.md` records the iterations: the original analyzer, trend filters, momentum,
market timing and volatility targeting, each tuned on 2005–2016 and judged on 2017–2026.
The result (`stockanalyzer/strategy.py`) has two profiles. **Balanced** (default): half in 5 momentum
stocks (at most 2 per sector, invested less when markets get wild), half in an asset-class trend mix
of stock, bond and gold funds. In testing about 11–13% a year with a worst fall of about −15% to −20%,
roughly half the index's. **Growth**: the momentum stocks alone, more return and bigger falls.

`python -m stockanalyzer.live --dir paper` runs one live step: it checks the New York clock and
holidays, downloads today's prices, and makes virtual trades if needed. The GitHub Actions
workflow `.github/workflows/paper-trading.yml` runs it every hour while the market is open and
commits the account to `paper/` (`paper/README.md` shows value against the S&P 500, holdings
and trades). Scheduled workflows only run from the repository's default branch.

## 5. Real trading with Interactive Brokers

`python -m stockanalyzer.autotrade` trades the strategy in an IBKR account through IB Gateway on
your computer: dry run by default, paper account first, capped capital, and it never touches
holdings outside its own stock list. Setup and scheduling: **[IBKR.md](IBKR.md)**.

## Data sources

* `--source yahoo` (default): real prices through `yfinance`; needs internet.
* `--source csv --csv-dir data/`: your own `data/<TICKER>.csv` with `Date` and `Close`
  (and optionally `Open`, `High`, `Low`, `Volume`, `Adj Close`).
* `--source synthetic`: fake, reproducible prices for trying the tool offline. Results on it
  say nothing about real stocks.

## Tests

```bash
python -m pytest -q
```
