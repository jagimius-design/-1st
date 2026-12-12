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

## Conclusion

The robust result is **roughly market-level returns with about a third smaller crashes**
(worst fall about −21% against −32%), not reliable extra profit. That is what is run live.
Caveats: the stock list is today's large companies (survivorship bias flatters the past), and the
future may differ from 2005–2026.

## Reproduce

```bash
cd stock-analyzer/research
python fetch.py
python iter1.py
python iter2.py
python iter3.py
python iter4.py
python check_module.py
```

`check_module.py` replays the live code (`stockanalyzer/strategy.py`) over the test period:
+18.0% a year, Sharpe 0.92, worst fall −23.2%, close to the research version.
