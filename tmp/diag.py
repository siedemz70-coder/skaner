import sys; sys.path.insert(0, "."); import yfinance as yf, pandas as pd, skaner
for t in ["^GSPC","MU","BTC-USD","HG=F","KGHM.WA","CDR.WA"]:
    df = skaner._one(yf, t, 1)
    print(t, None if df is None else df.tail(2)[["Close"]].to_dict())
