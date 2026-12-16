import yfinance as yf, pandas as pd, datetime as dt
print("UTC now", dt.datetime.utcnow(), "yfinance", yf.__version__)
for t in ["^GSPC","MU","BTC-USD","HG=F","KGHM.WA"]:
    for aa in (True, False):
        df = yf.download(t, period="10d", interval="1d", auto_adjust=aa, progress=False, threads=False)
        if isinstance(df.columns, pd.MultiIndex): df.columns = df.columns.get_level_values(0)
        print(f"== {t} auto_adjust={aa} index tz={df.index.tz}")
        print(df.tail(4).to_string())
    h = yf.Ticker(t).history(period="5d")
    print("history():"); print(h.tail(3)[["Close"]].to_string())
