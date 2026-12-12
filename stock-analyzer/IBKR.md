# Trading the strategy with Interactive Brokers

`stockanalyzer/autotrade.py` trades the researched strategy (see `research/RESULTS.md`) in your IBKR
account. It runs on your own computer, next to IBKR's IB Gateway app, once per trading day.

**Balanced profile (default):** half in 5 momentum US stocks (at most 2 per sector), half in an
asset-class trend mix of funds: US large and small companies, developed markets outside the US,
US Treasuries and gold, each switched to short-term Treasuries while it is in a downtrend.
In testing it made about 11–13% a year with a worst fall of about −15% to −20% (S&P 500: about −32% to −55%).
It trails the index in strong bull markets. `--profile growth` runs the momentum stocks alone:
more return, worst falls of −21% to −39%. Not guaranteed profit; only use money you can leave alone.

**EU investors (`--region eu`, the default):** US-listed funds are not sold to EU retail investors,
so the funds are bought as UCITS versions in USD on the London Stock Exchange:

| Tracks | Fund bought |
|---|---|
| S&P 500 | CSPX, iShares Core S&P 500 UCITS ETF USD (Acc) |
| Developed markets outside the US | EXUS, Xtrackers MSCI World ex USA UCITS ETF 1C |
| US small companies | R2US, SPDR Russell 2000 US Small Cap UCITS ETF |
| US Treasuries 7–10 years | CBU0, iShares $ Treasury Bond 7-10yr UCITS ETF USD (Acc) |
| US Treasuries 20+ years | IDTL, iShares $ Treasury Bond 20+yr UCITS ETF USD (Dist) |
| Gold | IGLN, iShares Physical Gold ETC |
| Short-term US Treasuries (the safe place) | IB01, iShares $ Treasury Bond 0-1yr UCITS ETF USD (Acc) |

Signals still come from the long price histories of the US-listed equivalents. Before going live,
look each fund up in IBKR to confirm you can trade it; the script also checks every contract
with IBKR and sends nothing if one is unknown. The London exchange closes at 11:30 New York time,
so with `--region eu` the script only trades between 9:45 and 11:15 New York time.

## 1. One-time setup

1. **IBKR account.** Open one at interactivebrokers.com (or use your existing one).
   Every account comes with a free **paper trading** account (fake money); its id starts with `DU`.
2. **Convert to US dollars.** These are US stocks. In IBKR, convert the amount you want the
   strategy to use into USD; the script only spends USD cash.
3. **Install IB Gateway** (the "stable" version) from IBKR's website. Log in with your **paper** account first.
4. **Turn on the API** in IB Gateway: Configure → Settings → API → Settings:
   - tick *Enable ActiveX and Socket Clients*;
   - untick *Read-Only API*;
   - keep *Allow connections from localhost only* ticked;
   - note the port: **4002** paper, **4001** live.
   - Under Settings → Lock and Exit, set *Auto restart* so the session survives the nightly reset.
     IBKR still asks for a fresh login with two-factor authentication about once a week.
5. **Install Python 3.10+ and this project:**
   ```bash
   git clone -b claude/affectionate-franklin-kzzs2e https://github.com/jagimius-design/-1st.git
   ```
   ```bash
   cd -- -1st/stock-analyzer && pip install -r requirements.txt
   ```

No IBKR market data subscription is needed: prices for the signals come from Yahoo Finance, and
orders are market orders.

## 2. Try it, step by step

| Step | Command | What happens |
|---|---|---|
| Dry run (paper) | `python -m stockanalyzer.autotrade --port 4002 --max-capital 10000` | Prints the orders it would place. Sends nothing. |
| Paper trading | add `--execute` | Places orders in the paper account. Run this for a few weeks. |
| Real money | `--port 4001 --max-capital 10000 --execute --live` | Live account. Start with a small `--max-capital`. |

Run it between 9:45 and 11:15 New York time on a trading day (15:45–17:15 in most of the EU); outside that it does nothing.

## 3. Run it every day automatically

Edit the settings at the top of `run_autotrade.sh`, then schedule it for about **10:15 New York
time** (16:15 Central European time) on weekdays. IB Gateway must be running and logged in.

**Mac / Linux** (`crontab -e`; times are your computer's local time; this is for Central European time):
```
15 16 * * 1-5 /path/to/-1st/stock-analyzer/run_autotrade.sh
```
**Windows:** Task Scheduler → Create Basic Task → Weekly, Mon–Fri, 16:15 → Start a program:
`python` with arguments `-m stockanalyzer.autotrade --port 4002 --max-capital 10000`
and "Start in" set to the `stock-analyzer` folder.

The output goes to `~/.stockanalyzer/run.log`, and every order to `~/.stockanalyzer/autotrade_log.txt`.

## Safety rules built in

- **Dry run by default:** nothing is sent without `--execute`.
- **Live needs `--live`:** a live account (id not starting `DU`) is refused without it.
- **Hands off your other holdings:** only stocks in the strategy's list are bought or sold.
  ETFs and anything else you hold are never touched.
- **Capped:** it never manages more than `--max-capital` dollars, and never buys with money
  it does not have (it keeps 2% spare for price moves).
- **Kill switch:** create a file named `STOP` in `~/.stockanalyzer/` and every run stops.
- **No duplicates:** if orders for its stocks are still open, it does nothing and asks you to check.
- **No guessing:** if prices fail to download, no trades are made that day.

## Things to know

- **Whole shares only.** With a small budget, some holdings cost more than their share of the
  budget and are skipped (the script says so; one CSPX share is about 770 USD). About **10,000 USD or more** works well.
- **Exchange holidays differ.** If London is closed on a US trading day, fund orders wait; the next
  run sees them as open orders and does nothing until they clear.
- **Trading volume:** a new set of stocks each month and fund switches when trends change (up to
  about 15 orders a month), plus occasional size adjustments. Check IBKR's commission for your plan and country.
- **Taxes:** each sale is a taxable event. IBKR provides annual statements; keep the log too.
- This is an educational project, not financial advice.
