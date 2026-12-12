# Strategy research: what was tried and what held up

All tests use real daily prices from Yahoo Finance (2004 to December 2026) for 77 large US stocks
plus index ETFs. Every strategy decides at a day's close using only data up to then, trades at
the next day's open, and pays 0.1% per trade for commission and slippage.

**Tuning period:** 2005–2016. Choices were made here.
**Test period:** 2017–2026 (includes the 2020 crash and the 2022 bear market). Used only to judge.

## Benchmark

| | Tuning: return a year | Sharpe | Worst fall | Test: return a year | Sharpe | Worst fall |
|---|---:|---:|---:|---:|---:|---:|
| S&P 500 (SPY), buy and hold | +7.4% | 0.47 | −55.4% | +13.9% | 0.84 | −32.0% |

## Iterations

| # | Strategy | Tuning return | Sharpe | Worst | Test return | Sharpe | Worst |
|---|---|---:|---:|---:|---:|---:|---:|
| 1 | Original analyzer (6-signal score), per stock | +6.7% | 0.86 | −14.0% | +6.3% | 0.88 | −9.7% |
| 1 | Hold each stock while above its 200-day average | +8.3% | 0.87 | −18.6% | +7.6% | 0.89 | −13.0% |
| 2 | Top 10 by 12-month momentum, monthly | +15.1% | 0.76 | −42.3% | +17.5% | 0.84 | −28.0% |
| 2 | Top 10 momentum + "cash when SPY below 200-day" | +16.4% | **1.04** | −19.7% | +8.9% | 0.55 | −26.6% |
| 2 | ETF dual momentum (SPY/QQQ/EFA vs bonds/gold) | +8.6% | 0.54 | −45.3% | +14.1% | 0.76 | −32.4% |
| 3 | Top 10 momentum, volatility target 15% | +12.2% | 0.84 | −30.9% | +12.0% | 0.80 | −15.5% |
| 3 | **Top 5 momentum, volatility target 20%** (chosen) | +14.9% | 0.82 | −38.8% | +19.0% | 0.96 | −20.8% |
| 3 | 50% momentum + 50% SPY, volatility target 15% | +10.0% | 0.75 | −34.9% | +12.3% | 0.88 | −16.8% |

**Lesson from iteration 2:** the best strategy in the tuning period (Sharpe 1.04) collapsed on
new data. Its market-timing switch sold near the bottoms of 2018, 2020 and 2022 and missed the
rebounds. A good backtest is not evidence by itself.

## Stress test of the chosen strategy (iteration 4)

The chosen strategy was picked with the test results in view, so it was checked for luck:

- **Nearby settings** (top 3–10 stocks, volatility target 15–25%): test returns +12% to +21% a year,
  worst falls −16% to −31%. No cliff edge; fewer stocks means more return and more risk.
- **Without Nvidia:** test return falls from +19.0% to **+14.9%** a year (SPY +13.9%).
  Much of the headline profit was one stock.
- **200 random 60% subsets of the stocks:**
  - Beat SPY's return in only **52%** of them (median +0.3% a year, range −4.2% to +3.4%).
  - Had a higher Sharpe in 34% of them.
  - Had a **smaller worst fall in 100%** of them.

## Iteration 5: improvements with a real-world reason

Changes chosen for a reason, not by tuning, then checked without Nvidia and on random stock subsets.

| Strategy | Tuning return | Sharpe | Worst | Test return | Sharpe | Worst |
|---|---:|---:|---:|---:|---:|---:|
| A: previous strategy (top 5 momentum, volatility target 20%) | +14.9% | 0.82 | −38.8% | +19.0% | 0.96 | −20.8% |
| B: A + idle cash in short Treasuries | +15.0% | 0.83 | −37.8% | +18.9% | 0.96 | −20.8% |
| **C: A + at most 2 stocks per sector** ("Growth") | +16.2% | 0.89 | −38.8% | +21.0% | 1.06 | −21.1% |
| D: C + blended 3/6/12-month momentum | +14.1% | 0.81 | −37.5% | +16.2% | 0.88 | −22.9% |
| F: asset-class trend alone (6 funds, else short Treasuries) | +5.8% | 0.81 | −9.5% | +5.5% | 0.78 | −15.5% |
| **G: 50% C + 50% asset-class trend** ("Balanced") | +11.3% | 0.97 | −19.2% | +13.4% | 1.09 | −15.4% |
| H: 60% SPY + 40% C | +11.1% | 0.69 | −48.1% | +17.0% | 1.02 | −25.2% |

- **Interest on idle cash (B)** added almost nothing: rates were near zero for much of the period and
  daily switching cost about as much as it earned. In a broker account, cash earns interest anyway.
- **Sector limit (C)** helped in both periods, and still did without Nvidia (+16.3% against +14.9%
  for A in the test period). Across 150 random stock subsets it beat SPY's return in 70% (A: 58%)
  with a typical test return of +15.9% a year.
- **Balanced (G)** had the best return for the risk in both periods, and its worst fall was half
  the index's. On random subsets it had a smaller worst fall than SPY 100% of the time and a better
  Sharpe 77% of the time, but a **lower return in 99%** of them for 2017–2026, a strong decade for US
  stocks (typical +11.0% a year against +13.9%). In 2005–2016, a decade with a crash, it clearly beat SPY.
- Using 4, 5 or 6 funds in the trend part gave similar results (`iter6.py`): it does not hinge on one fund.

## Conclusion

Two profiles are offered, both run by `stockanalyzer/strategy.py`:

| Profile | Expect (from the tests) | Worst fall seen |
|---|---|---|
| **Balanced** (default) | about the index's return over a full cycle: behind it in booms, ahead in busts | about −15% to −20% |
| Growth | a bit above the index, mostly from momentum | about −21% to −39% |

Replaying the live code day by day over 2017–2026 (`check_module.py`): Balanced +12.8% a year,
Sharpe 1.05, worst fall −13.5%; Growth +19.7% a year, Sharpe 1.00, worst fall −21.1%.

Caveats: the stock list is today's large companies (survivorship bias flatters the past), the test
period has now been looked at several times (so it is less independent than at the start), and the
future may differ from 2005–2026. These are tests, not promises.

## Reproduce

```bash
cd stock-analyzer/research
python fetch.py
python iter1.py
python iter2.py
python iter3.py
python iter4.py
python iter5.py
python iter5_check.py
python iter6.py
python check_module.py balanced
python check_module.py growth
```


## Against the S&P 500 and the Nasdaq-100 (`compare.py`)

The live code replayed day by day, with costs; the indexes are simply held (SPY, QQQ).

| 2005–2026 | Return a year | Swings (volatility) | Return per unit of risk | Worst fall | Longest below a previous high | 1 became |
|---|---:|---:|---:|---:|---:|---:|
| Balanced | +11.6% | 11.9% | 0.98 | −19.2% | 1.8 years | 11.2 |
| Growth | +17.1% | 19.3% | 0.89 | −38.7% | 3.1 years | 32.0 |
| S&P 500 | +10.3% | 18.3% | 0.56 | −55.4% | 4.8 years | 8.6 |
| Nasdaq-100 | +14.3% | 21.5% | 0.67 | −52.3% | 3.0 years | 18.6 |

| Crash | Balanced | Growth | S&P 500 | Nasdaq-100 |
|---|---:|---:|---:|---:|
| 2008 financial crisis (Oct 2007–Mar 2009) | −16.1% | −36.2% | −55.0% | −50.4% |
| 2020 Covid crash (Feb–Mar 2020) | −9.1% | −16.0% | −31.8% | −26.6% |
| 2022 bear market (Jan–Oct 2022) | −5.5% | −1.3% | −23.8% | −33.8% |

In 2017–2026 alone the Nasdaq-100 made +19.0% a year against Balanced's +12.8%. The stock half of
both profiles comes from today's large companies, which flatters their past results; the indexes
have no such advantage.
