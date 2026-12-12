import yfinance as yf, pandas as pd
U = """AAPL MSFT AMZN GOOGL META NVDA INTC CSCO ORCL IBM QCOM TXN ADBE CRM
JPM BAC WFC C GS MS AXP USB
JNJ PFE MRK ABT LLY BMY AMGN GILD CVS UNH MDT
XOM CVX COP SLB OXY
PG KO PEP WMT COST MCD NKE SBUX HD LOW TGT DIS CMCSA VZ T
BA CAT GE MMM HON UPS LMT DE F GM
NEE DUK SO D
AMT SPG PLD
WBA KHC MO PM CL KMB GIS
SPY QQQ IWM EFA TLT IEF GLD SHY""".split()
d = yf.download(U, start="2004-01-01", auto_adjust=True, progress=False, group_by="column")
for f in ["Open","Close"]:
    d[f].to_csv(f"{f.lower()}.csv")
print(d["Close"].shape, d["Close"].index[0], d["Close"].index[-1])
print(d["Close"].iloc[0].isna().sum(), "tickers missing at start:", list(d["Close"].columns[d["Close"].iloc[0].isna()]))
