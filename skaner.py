#!/usr/bin/env python3
"""
SKANER XTB – akcje, ETF-y, metale, surowce, indeksy, waluty i krypto: analiza techniczna, newsy i skalibrowane prawdopodobieństwo wzrostu.

 1. Pobiera dzienne notowania (Yahoo Finance) dla instrumentów z watchlist.txt
    (symbole jak w xStation: AAPL.US, CDR.PL, SAP.DE, BITCOIN, ETHEREUM ...).
 2. Liczy wskaźniki: SMA50/200, RSI14, MACD, ATR, Bollinger %B, momentum, wolumen,
    odległość od szczytu 52 tyg., siłę względną vs indeks/BTC, reżim rynku.
 3. Uczy osobne modele dla akcji, surowców, indeksów, walut i krypto (regresja logistyczna,
    gradient boosting lub ich połączenie – wybiera najlepszy). Cechy: technika + makro (VIX, rentowności, dolar).
    Sprawdza je na danych, których nie widziały, i pokazuje realną skuteczność.
    Jeśli model nie bije losowości, wyniki są ściągane do poziomu bazowego.
 4. Pobiera fundamenty, rekomendacje analityków i daty wyników spółek, newsy (Google News RSS)
    dla każdego instrumentu + tło makro, krypto i surowce, indeks Fear & Greed. Z kluczem API newsy ocenia AI.
 5. Zapisuje raport HTML + CSV i otwiera raport w przeglądarce.

To NIE jest porada inwestycyjna. Prawdopodobieństwa pochodzą z danych historycznych.
"""
import argparse, datetime as dt, html, json, math, os, re, sys, time, urllib.parse, urllib.request, warnings
import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")
try:  # konsola Windows (cp1250/cp852) nie zawsze obsługuje polskie znaki
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass
HERE = os.path.dirname(os.path.abspath(__file__))
# serwery (np. GitHub) chodzą w UTC – godziny w raporcie pokazujemy według czasu polskiego
if hasattr(time, "tzset") and not os.environ.get("TZ"):
    os.environ["TZ"] = "Europe/Warsaw"
    time.tzset()

# ---------- symbole XTB -> Yahoo ----------

ODSWIEZ_JS = ("<script>(function(){var v=document.querySelector('meta[name=wersja]');if(!v)return;"
    "function sprawdz(){fetch(location.pathname+'?t='+Date.now(),{cache:'no-store'}).then(function(r){return r.text()})"
    ".then(function(t){var m=t.match(/name=.wersja. content=.(\\d+)/);if(m&&m[1]!==v.content)"
    "location.replace(location.pathname+'?v='+m[1]);}).catch(function(){});}"
    "sprawdz();document.addEventListener('visibilitychange',function(){if(!document.hidden)sprawdz();});})();</script>")
INNY_LINK = "<a href='pelny/'>🌍 Pełny skan (~2300 spółek)</a>"
SUFFIX = {"US": "", "PL": ".WA", "DE": ".DE", "UK": ".L", "FR": ".PA", "NL": ".AS",
          "ES": ".MC", "IT": ".MI", "CH": ".SW", "BE": ".BR", "PT": ".LS", "SE": ".ST",
          "DK": ".CO", "NO": ".OL", "FI": ".HE", "CZ": ".PR"}
# kilka kandydatów na indeks – bierzemy pierwszy, który się pobierze; inaczej średnia spółek z listy
BENCH = {"US": ["SPY"], "PL": ["WIG20.WA", "ETFBW20TR.WA"], "DE": ["^GDAXI"], "UK": ["^FTSE"],
         "FR": ["^FCHI"], "NL": ["^AEX"], "ES": ["^IBEX"], "IT": ["FTSEMIB.MI"], "CH": ["^SSMI"],
         "CRYPTO": ["BTC-USD"], "CMD": ["DX-Y.NYB", "UUP"], "FX": ["DX-Y.NYB", "UUP"], "IDX": ["^GSPC", "SPY"]}
# Surowce, indeksy i waluty: nazwa w xStation -> (ticker Yahoo, rynek, zapytanie do newsów)
OTHER = {
    "GOLD": ("GC=F", "CMD", "gold price"), "SILVER": ("SI=F", "CMD", "silver price"),
    "PLATINUM": ("PL=F", "CMD", "platinum price"), "PALLADIUM": ("PA=F", "CMD", "palladium price"),
    "COPPER": ("HG=F", "CMD", "copper price"), "OIL": ("BZ=F", "CMD", "Brent oil price"),
    "OIL.WTI": ("CL=F", "CMD", "WTI crude oil price"), "NATGAS": ("NG=F", "CMD", "natural gas price"),
    "GASOLINE": ("RB=F", "CMD", "gasoline futures"), "ALUMINIUM": ("ALI=F", "CMD", "aluminium price"),
    "WHEAT": ("ZW=F", "CMD", "wheat price"), "CORN": ("ZC=F", "CMD", "corn price"),
    "SOYBEAN": ("ZS=F", "CMD", "soybean price"), "COFFEE": ("KC=F", "CMD", "coffee price"),
    "COCOA": ("CC=F", "CMD", "cocoa price"), "SUGAR": ("SB=F", "CMD", "sugar price"),
    "US500": ("^GSPC", "IDX", "S&P 500"), "US100": ("^NDX", "IDX", "Nasdaq 100"),
    "US30": ("^DJI", "IDX", "Dow Jones"), "US2000": ("^RUT", "IDX", "Russell 2000"),
    "DE40": ("^GDAXI", "IDX", "DAX"), "UK100": ("^FTSE", "IDX", "FTSE 100"),
    "FRA40": ("^FCHI", "IDX", "CAC 40"), "EU50": ("^STOXX50E", "IDX", "Euro Stoxx 50"),
    "JP225": ("^N225", "IDX", "Nikkei 225"), "HK.CASH": ("^HSI", "IDX", "Hang Seng"),
    "W20": ("WIG20.WA", "IDX", "WIG20"), "VIX": ("^VIX", "IDX", "VIX volatility"),
    "EURUSD": ("EURUSD=X", "FX", "EUR/USD"), "GBPUSD": ("GBPUSD=X", "FX", "GBP/USD"),
    "USDJPY": ("USDJPY=X", "FX", "USD/JPY"), "USDCHF": ("USDCHF=X", "FX", "USD/CHF"),
    "EURPLN": ("EURPLN=X", "FX", "kurs euro złoty"), "USDPLN": ("USDPLN=X", "FX", "kurs dolara złoty"),
    "CHFPLN": ("CHFPLN=X", "FX", "kurs franka złoty"), "GBPPLN": ("GBPPLN=X", "FX", "kurs funta złoty"),
    "EURCHF": ("EURCHF=X", "FX", "EUR/CHF"), "AUDUSD": ("AUDUSD=X", "FX", "AUD/USD"),
}
MACRO_T = ["^VIX", "^TNX", "DX-Y.NYB"]
GROUP = {"CRYPTO": "krypto", "CMD": "surowce", "IDX": "indeksy", "FX": "waluty"}
GROUP_TITLES = [("akcje", "Akcje i ETF-y"), ("surowce", "Metale i surowce"), ("indeksy", "Indeksy"),
                ("waluty", "Waluty"), ("krypto", "Kryptowaluty")]

def group_of(market):
    return GROUP.get(market, "akcje")

H2 = 120   # drugi horyzont: ok. pół roku

def horizon_for(group, H):
    """Krypto handluje 7 dni w tygodniu, reszta ~5 – przeliczamy sesje na wiersze danych."""
    return round(H * 7 / 5) if group == "krypto" else H
CRYPTO = {"BITCOIN": "BTC", "ETHEREUM": "ETH", "LITECOIN": "LTC", "RIPPLE": "XRP", "BITCOINCASH": "BCH",
          "DOGECOIN": "DOGE", "SOLANA": "SOL", "CARDANO": "ADA", "POLKADOT": "DOT", "CHAINLINK": "LINK",
          "STELLAR": "XLM", "UNISWAP": "UNI", "AVALANCHE": "AVAX", "TRON": "TRX", "POLYGON": "POL",
          "COSMOS": "ATOM", "TEZOS": "XTZ", "EOS": "EOS", "BINANCECOIN": "BNB", "BNB": "BNB",
          "SHIBA": "SHIB", "AAVE": "AAVE", "NEAR": "NEAR", "APTOS": "APT", "SUI": "SUI",
          "ARBITRUM": "ARB", "PEPE": "PEPE", "TONCOIN": "TON", "HEDERA": "HBAR", "MONERO": "XMR"}
CRYPTO_NAMES = {v: k.capitalize() for k, v in CRYPTO.items()}

def xtb_to_yahoo(sym):
    """Zwraca (ticker Yahoo, rynek). Rynek 'CRYPTO' dla kryptowalut."""
    sym = sym.strip().upper()
    if sym in OTHER:
        return OTHER[sym][0], OTHER[sym][1]
    if sym in CRYPTO:
        return CRYPTO[sym] + "-USD", "CRYPTO"
    if sym.endswith("-USD"):
        return sym, "CRYPTO"
    if "." not in sym:
        return sym, "US"
    base, mkt = sym.rsplit(".", 1)
    return base.replace(".", "-") + SUFFIX.get(mkt, "." + mkt), mkt

# ---------- dane ----------
def _uzupelnij_zamkniecie(yf, t, df):
    """Yahoo często podaje ostatnią zamkniętą sesję z pustym kursem zamknięcia (NaN) przez wiele godzin.
    Wtedy bierzemy zamknięcie z danych godzinowych tej sesji, żeby nie liczyć na kursie sprzed 2 dni."""
    try:
        braki = df.index[df["Close"].isna()][-3:]
        if not len(braki):
            return df
        h = yf.download(t, period="7d", interval="60m", auto_adjust=True, progress=False, threads=False)
        if h is None or h.empty:
            return df
        if isinstance(h.columns, pd.MultiIndex):
            h.columns = h.columns.get_level_values(0)
        h = h.dropna(subset=["Close"])
        dni = pd.to_datetime(h.index).tz_localize(None).normalize() if h.index.tz is None else \
            pd.to_datetime(h.index.tz_convert(h.index.tz)).tz_localize(None).normalize()
        df = df.copy()
        for d in braki:
            hd = h[dni == pd.Timestamp(d).normalize()]
            if len(hd):
                df.loc[d, "Close"] = float(hd["Close"].iloc[-1])
                for c, v in (("Open", hd["Open"].iloc[0]), ("High", hd["High"].max()), ("Low", hd["Low"].min())):
                    if pd.isna(df.loc[d, c]):
                        df.loc[d, c] = float(v)
    except Exception as e:
        print(f"  ! nie udało się uzupełnić zamknięcia {t}: {e}")
    return df

def _one(yf, t, years):
    for attempt in range(3):
        try:
            df = yf.download(t, period=f"{years}y", interval="1d", auto_adjust=True,
                             progress=False, threads=False)
            if df is None or df.empty:
                return None
            if isinstance(df.columns, pd.MultiIndex):
                df.columns = df.columns.get_level_values(0)
            df = df.loc[:, ~df.columns.duplicated()]
            df = df[["Open", "High", "Low", "Close", "Volume"]]
            df = _uzupelnij_zamkniecie(yf, t, df)
            df = df.dropna(subset=["Close"])
            df["Open"] = df["Open"].fillna(df["Close"])     # Yahoo czasem gubi maksimum/minimum sesji (np. GPW)
            df["High"] = df["High"].fillna(df[["Open", "Close"]].max(axis=1))
            df["Low"] = df["Low"].fillna(df[["Open", "Close"]].min(axis=1))
            df.index = pd.to_datetime(df.index).tz_localize(None).normalize()
            return df[~df.index.duplicated(keep="last")]
        except Exception as e:
            if "Rate" in type(e).__name__ or "rate" in str(e).lower():
                time.sleep(5 * (attempt + 1))
                continue
            return None
    return None

def download(tickers, years):
    import yfinance as yf
    out = {}
    for i, t in enumerate(tickers, 1):
        df = _one(yf, t, years)
        if df is not None and len(df) > 300:
            out[t] = df
        else:
            print(f"  ! brak/za mało danych: {t}")
        if i % 10 == 0:
            print(f"  …{i}/{len(tickers)}")
        time.sleep(0.3)
    return out

# godzina zamknięcia dziennej świecy (UTC) – wcześniej dzisiejsza świeca jest niedokończona
CLOSE_UTC = {"US": 21.25, "PL": 16.5, "UK": 16.75, "CRYPTO": 24.0, "FX": 22.0, "CMD": 22.0, "IDX": 22.0}

def drop_partial(df, market, now=None):
    """Usuwa dzisiejszą, jeszcze niezamkniętą świecę – wskaźniki liczymy tylko z pełnych sesji."""
    now = now or dt.datetime.now(dt.timezone.utc)
    if df is None or not len(df):
        return df
    today = pd.Timestamp(now.date())
    if df.index[-1] >= today and now.hour + now.minute / 60 < CLOSE_UTC.get(market, 16.75):
        return df.iloc[:-1]
    return df

def scan_label(now=None):
    h = (now or dt.datetime.now(dt.timezone.utc)).hour
    return ("skan poranny (przed otwarciem w Europie)" if h < 9 else
            "skan przed otwarciem w USA" if h < 15 else "skan po zamknięciu sesji")

# ---------- wskaźniki ----------
def rsi(c, n=14):
    d = c.diff()
    up = d.clip(lower=0).ewm(alpha=1 / n, adjust=False).mean()
    dn = (-d.clip(upper=0)).ewm(alpha=1 / n, adjust=False).mean()
    return 100 - 100 / (1 + up / dn.replace(0, np.nan))

def features(df, bench_close, macro=None):
    c, h, l = df.Close, df.High, df.Low
    v = df.Volume.astype(float).replace(0, np.nan)
    f = pd.DataFrame(index=df.index)
    for n in (20, 60, 120, 250):
        f[f"mom_{n}"] = c / c.shift(n) - 1
    sma50, sma200 = c.rolling(50).mean(), c.rolling(200).mean()
    f["dist_sma50"] = c / sma50 - 1
    f["dist_sma200"] = c / sma200 - 1
    f["golden"] = (sma50 > sma200).astype(float)
    f["rsi"] = rsi(c) / 100 - 0.5
    macd = c.ewm(span=12, adjust=False).mean() - c.ewm(span=26, adjust=False).mean()
    f["macd_hist"] = (macd - macd.ewm(span=9, adjust=False).mean()) / c
    tr = pd.concat([h - l, (h - c.shift()).abs(), (l - c.shift()).abs()], axis=1).max(axis=1)
    f["atr_pct"] = tr.rolling(14).mean() / c
    mid, sd = c.rolling(20).mean(), c.rolling(20).std()
    f["bb_pctb"] = ((c - (mid - 2 * sd)) / (4 * sd).replace(0, np.nan) - 0.5).clip(-2, 2)
    f["vol_trend"] = np.log(v.rolling(20, min_periods=10).mean() / v.rolling(60, min_periods=30).mean()).fillna(0)
    f["from_high"] = c / c.rolling(250).max() - 1
    b = bench_close.reindex(df.index).ffill()
    f["rel_str_60"] = (c / c.shift(60)) / (b / b.shift(60)) - 1
    f["regime"] = (b > b.rolling(200).mean()).astype(float)
    # --- dodatkowe wskaźniki techniczne ---
    up, dn = h.diff(), -l.diff()
    pdm = up.where((up > dn) & (up > 0), 0.0)
    ndm = dn.where((dn > up) & (dn > 0), 0.0)
    atr14 = tr.ewm(alpha=1 / 14, adjust=False).mean()
    pdi = 100 * pdm.ewm(alpha=1 / 14, adjust=False).mean() / atr14
    ndi = 100 * ndm.ewm(alpha=1 / 14, adjust=False).mean() / atr14
    dx = 100 * (pdi - ndi).abs() / (pdi + ndi).replace(0, np.nan)
    f["adx"] = dx.ewm(alpha=1 / 14, adjust=False).mean() / 100           # siła trendu
    f["di_diff"] = (pdi - ndi) / 100                                        # kierunek trendu
    lo14, hi14 = l.rolling(14).min(), h.rolling(14).max()
    f["stoch"] = (c - lo14) / (hi14 - lo14).replace(0, np.nan) - 0.5        # stochastyk %K
    obv = (np.sign(c.diff()).fillna(0) * v.fillna(0)).cumsum()
    f["obv_slope"] = ((obv - obv.shift(20)) / (v.rolling(20, min_periods=10).mean() * 20)).fillna(0)
    f["from_low"] = c / c.rolling(250).min() - 1
    f["breakout20"] = c / h.rolling(20).max().shift(1) - 1                  # wybicie ponad 20-dniowy szczyt
    f["atr_rank"] = f["atr_pct"].rolling(250, min_periods=100).rank(pct=True) - 0.5  # reżim zmienności
    f["ret_5"] = c / c.shift(5) - 1
    f["mom_vol"] = f["mom_120"] / (f["atr_pct"] * math.sqrt(120)).replace(0, np.nan)  # momentum na jednostkę ryzyka                                          # krótkoterminowe odwrócenie
    mon = df.index.month
    f["month_sin"], f["month_cos"] = np.sin(2 * np.pi * mon / 12), np.cos(2 * np.pi * mon / 12)
    # --- tło makro (to samo dla wszystkich instrumentów w danym dniu) ---
    if macro is not None and len(macro):
        mm = macro.reindex(df.index).ffill()
        for col in macro.columns:
            f[col] = mm[col].fillna(0)
    f = f.replace([np.inf, -np.inf], np.nan)
    # przycięcie skrajności (np. groszowe altcoiny), żeby nie rozwalały modelu
    for col in f.columns:
        if col not in ("golden", "regime"):
            f[col] = f[col].clip(-5, 5)
    return f

def macro_frame(data):
    """Cechy makro z historią: strach (VIX), rentowność 10-letnich obligacji USA, siła dolara."""
    m = pd.DataFrame()
    if "^VIX" in data:
        vix = data["^VIX"].Close
        m["vix_lvl"] = np.log(vix / 20)
        m["vix_chg20"] = vix / vix.shift(20) - 1
    if "^TNX" in data:
        tnx = data["^TNX"].Close
        m["us10y_chg60"] = (tnx - tnx.shift(60)) / 10   # zmiana rentowności w pkt proc./10
    if "DX-Y.NYB" in data:
        dxy = data["DX-Y.NYB"].Close
        m["usd_mom60"] = dxy / dxy.shift(60) - 1
    return m

# ---------- model: regresja logistyczna (numpy, L2) ----------
class Logit:
    def fit(self, X, y, l2=10.0, iters=500, lr=0.5):
        self.mu, self.sd = X.mean(0), X.std(0) + 1e-9
        Z = np.c_[np.ones(len(X)), (X - self.mu) / self.sd]
        w = np.zeros(Z.shape[1])
        for _ in range(iters):
            p = 1 / (1 + np.exp(-np.clip(Z @ w, -30, 30)))
            g = Z.T @ (p - y) / len(y) + l2 * np.r_[0, w[1:]] / len(y)
            w -= lr * g
        self.w = w
        return self

    def predict(self, X):
        Z = np.c_[np.ones(len(X)), (X - self.mu) / self.sd]
        return 1 / (1 + np.exp(-np.clip(Z @ self.w, -30, 30)))

def auc(y, p):
    order = np.argsort(p, kind="mergesort")
    r = np.empty(len(p)); r[order] = np.arange(1, len(p) + 1)
    pos = y == 1
    n1, n0 = pos.sum(), (~pos).sum()
    return float((r[pos].sum() - n1 * (n1 + 1) / 2) / (n1 * n0)) if n1 and n0 else float("nan")

class GBM:
    """Gradient boosting (scikit-learn) – łapie nieliniowe zależności, np. 'RSI niskie, ALE tylko w trendzie'."""
    def fit(self, X, y):
        from sklearn.ensemble import HistGradientBoostingClassifier
        self.m = HistGradientBoostingClassifier(max_depth=3, learning_rate=0.05, max_iter=200,
                                                min_samples_leaf=max(50, len(y) // 200),
                                                l2_regularization=1.0, random_state=0)
        self.m.fit(X, y)
        return self

    def predict(self, X):
        return self.m.predict_proba(X)[:, 1]

class Ensemble:
    def __init__(self, models):
        self.models = models

    def predict(self, X):
        return np.mean([m.predict(X) for m in self.models], axis=0)

def _make(kind, X, y):
    if kind == "logit":
        return Logit().fit(X, y)
    if kind == "gbm":
        return GBM().fit(X, y)
    return Ensemble([Logit().fit(X, y), GBM().fit(X, y)])

def _wilson(p, n, z=1.645):
    """90% przedział ufności dla częstości p z n obserwacji."""
    if n <= 0:
        return 0.0, 1.0
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    w = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return max(0.0, c - w), min(1.0, c + w)

def _pav(vals, weights):
    """Wymusza monotoniczność (wyższy wynik modelu => nie niższa częstość) – algorytm PAV."""
    blocks = [[v, w, 1] for v, w in zip(vals, weights)]
    i = 0
    while i < len(blocks) - 1:
        if blocks[i][0] > blocks[i + 1][0]:
            v1, w1, c1 = blocks[i]; v2, w2, c2 = blocks.pop(i + 1)
            blocks[i] = [(v1 * w1 + v2 * w2) / (w1 + w2), w1 + w2, c1 + c2]
            i = max(i - 1, 0)
        else:
            i += 1
    out = []
    for v, _, c in blocks:
        out += [v] * c
    return out

def _neutral(base, n):
    return None, dict(auc=float("nan"), base=base, top=float("nan"), brier=float("nan"), brier0=float("nan"),
                      n=n, shrink=0.0, kind="–", calib=None, ret_all=float("nan"), ret_top=float("nan"), folds=0)

def _kalibruj(p, y, r, base):
    """10 przedziałów wyniku modelu -> rzeczywista częstość (wygładzona i monotoniczna)."""
    edges = np.unique(np.quantile(p, np.linspace(0.1, 0.9, 9)))
    q = np.searchsorted(edges, p)
    rows = []
    for i in range(len(edges) + 1):
        m = q == i
        n = int(m.sum())
        if n == 0:
            continue
        hits = float(y[m].sum())
        rows.append(dict(raw=float(p[m].mean()), n=n, obs=hits / n,
                         freq=(hits + base * 30) / (n + 30), ret=float(np.nanmedian(r[m]))))
    for w, v in zip(rows, _pav([w["freq"] for w in rows], [w["n"] for w in rows])):
        w["cal"] = v
    return rows

def _zaufanie(d, e, dates, H):
    """Ile z odchyleń modelu od średniej naprawdę się sprawdzało (0..1).
    d = prognoza - średnia, e = wynik - średnia; oba wyłącznie z danych niewidzianych. Notowania z tych samych tygodni
    są od siebie zależne, więc niepewność liczymy na blokach długości 2 horyzontów, a nie na pojedynczych wierszach."""
    dd = float((d * d).sum())
    if dd <= 1e-12:
        return 0.0, 0.0
    beta = float((d * e).sum() / dd)
    _, kod = np.unique(dates, return_inverse=True)
    blok = kod // max(1, 2 * H)
    g = np.bincount(blok, weights=d * (e - beta * d))
    k = int((np.bincount(blok) > 0).sum())
    if k < 5:
        return 0.0, 0.0
    t = beta / (math.sqrt(float((g * g).sum()) * k / (k - 1)) / dd + 1e-12)
    return (float(np.clip(beta, 0, 1) * (1 - 1 / t ** 2)) if t > 1 else 0.0), float(t)

def train_group(frames, feats, H, label):
    """Test kroczący: model, kalibracja i zaufanie oceniane tylko na okresach późniejszych niż te, z których powstały.
    Zwraca (model, statystyki z tabelą kalibracji)."""
    data = pd.concat(frames).dropna(subset=feats + ["y"]).sort_index()
    dates = data.index.unique().sort_values()
    if len(data) < 2000 or len(dates) < 500:
        print(f"[{label}] za mało historii do rzetelnej nauki – wyniki będą neutralne.")
        return _neutral(float(data.y.mean()) if len(data) else 0.5, len(data))
    embargo = pd.Timedelta(days=int(H * 1.6) + 2)  # odstęp, żeby etykiety treningu nie zachodziły na test
    K = 8
    bounds = [dates[int(len(dates) * q)] for q in np.linspace(0.3, 1, K + 1)[:-1]] + [dates[-1] + pd.Timedelta(days=1)]
    try:
        import sklearn  # noqa: F401
        kinds = ["logit", "gbm"]
    except ImportError:
        kinds = ["logit"]
    preds = {k: [] for k in kinds}
    testy = []
    for i in range(K):
        tr = data[data.index < bounds[i] - embargo]
        te = data[(data.index >= bounds[i]) & (data.index < bounds[i + 1])]
        if len(tr) < 1000 or len(te) < 50:
            continue
        testy.append((bounds[i], te.index.values, te.y.values, te.r.values, float(tr.y.mean())))
        for k in list(preds):
            try:
                preds[k].append(_make(k, tr[feats].values, tr.y.values).predict(te[feats].values))
            except Exception as ex:
                print(f"  ! model {k}: {type(ex).__name__}")
                preds.pop(k)
    if len(testy) < 4 or not preds:
        return _neutral(float(data.y.mean()), len(data))
    if "gbm" in preds and "logit" in preds:
        preds["ensemble"] = [(x + z) / 2 for x, z in zip(preds["logit"], preds["gbm"])]
    # AUC liczone osobno w każdym okresie (łączenie okresów zawyża wynik), potem średnia
    srednie = {k: float(np.nanmean([auc(t[2], p) for t, p in zip(testy, ps)])) for k, ps in preds.items()}
    kind = "logit" if "logit" in srednie else next(iter(srednie))
    for k in srednie:
        if srednie[k] > srednie[kind] + 0.005:      # prostszy model wygrywa przy remisie
            kind = k
    ps = preds[kind]
    D, E, T, B, Y, TOP, R = [], [], [], [], [], [], []
    for i in range(2, len(testy)):                   # kalibracja tylko z wcześniejszych, już rozliczonych okresów
        start, d_i, y_i, r_i, b_i = testy[i]
        ok = [t[1] < np.datetime64(start - embargo) for t in testy[:i]]
        pp = np.concatenate([p[m] for p, m in zip(ps[:i], ok)])
        yy = np.concatenate([t[2][m] for t, m in zip(testy[:i], ok)])
        rr = np.concatenate([t[3][m] for t, m in zip(testy[:i], ok)])
        if len(pp) < 200:
            continue
        kal = _kalibruj(pp, yy, rr, b_i)
        c = np.interp(ps[i], [w["raw"] for w in kal], [w["cal"] for w in kal])
        sr = float((np.array([w["cal"] for w in kal]) * [w["n"] for w in kal]).sum() / sum(w["n"] for w in kal))
        D.append(c - sr); E.append(y_i - b_i); T.append(d_i); B.append(np.full(len(y_i), b_i)); Y.append(y_i)
        TOP.append(ps[i] >= np.quantile(ps[i], 0.8)); R.append(r_i)
    base = float(data.y.mean())
    p_all, y_all, r_all = np.concatenate(ps), np.concatenate([t[2] for t in testy]), np.concatenate([t[3] for t in testy])
    rows = _kalibruj(p_all, y_all, r_all, base)
    if not D:
        return _neutral(base, len(data))
    D, E, T, B, Y, TOP, R = map(np.concatenate, (D, E, T, B, Y, TOP, R))
    shrink, t_stat = _zaufanie(D, E, T, H)
    srodek = float(sum(w["cal"] * w["n"] for w in rows) / sum(w["n"] for w in rows))
    stats = dict(auc=srednie[kind], base=base, top=float(Y[TOP].mean()), n=len(data), kind=kind, shrink=shrink, t=t_stat,
                 brier=float(np.mean((B + D * shrink - Y) ** 2)), brier0=float(np.mean((B - Y) ** 2)), srodek=srodek,
                 calib=rows, folds=len(testy), ret_all=float(np.nanmean(R)), ret_top=float(np.nanmean(R[TOP])),
                 ret_med=float(np.nanmedian(r_all)), base_test=float(Y.mean()),
                 bloki=max(5, len(np.unique(data.index)) // max(1, H)))
    print(f"[{label}] model: {kind}; test kroczący ({len(testy)} okresów): AUC={stats['auc']:.3f} (0,5 = losowo); "
          f"najlepsze 20% sygnałów: zysk po kosztach w {stats['top']:.1%} przypadków vs średnio {stats['base_test']:.1%}, "
          f"średnio {stats['ret_top']:+.1%} vs {stats['ret_all']:+.1%}; zaufanie {shrink:.0%} (t={t_stat:.1f})")
    return _make(kind, data[feats].values, data.y.values), stats

def predict_one(model, st, x):
    """Zwraca (p_surowe, p_skalibrowane, dolna, górna granica 90%, oczekiwany zwrot po kosztach)."""
    base = st["base"]
    if model is None or not st.get("calib"):
        return base, base, *_wilson(base, max(st["n"], 1)), float("nan")
    p_raw = float(model.predict(x[None, :])[0])
    rows = st["calib"]
    xs = [r["raw"] for r in rows]
    p_cal = float(np.interp(p_raw, xs, [r["cal"] for r in rows]))
    p = float(np.clip(base + (p_cal - st["srodek"]) * st["shrink"], 0.02, 0.98))
    lo, hi = _wilson(p, st["bloki"])     # niezależnych okresów jest tyle, ile horyzontów w historii, a nie tyle, ile wierszy
    er = float(np.interp(p_raw, xs, [r["ret"] for r in rows]))
    er = st["ret_med"] + (er - st["ret_med"]) * st["shrink"]
    return p_raw, p, lo, hi, er

# ---------- newsy i sentyment ----------
POS_PL = ("wzrost wzrosł rośnie zysk rekord podnosi podniósł kupuj akumuluj przejęcie dywidend skup "
          "umow kontrakt lepsz powyżej odbici zgod pozytywn mocn").split()
NEG_PL = ("spad strat obniż sprzedaj redukuj pozew kar śledztw gorsz poniżej rozczarow upadłoś "
          "ostrzeż zwolnieni słab negatywn").split()
POS_EN = {"surge", "soar", "rally", "beat", "beats", "record", "upgrade", "upgraded", "inflows", "approval",
          "approved", "bullish", "jumps", "gains", "raises", "buyback", "partnership"}
NEG_EN = {"plunge", "crash", "slump", "miss", "misses", "downgrade", "downgraded", "outflows", "hack",
          "hacked", "lawsuit", "probe", "fine", "fines", "bearish", "falls", "drops", "ban", "fraud", "exploit"}

def news_for(query, lang="en", limit=12, days=7):
    try:
        import feedparser
    except ImportError:
        return []
    hl, gl, ceid = ("pl", "PL", "PL:pl") if lang == "pl" else ("en-US", "US", "US:en")
    url = (f"https://news.google.com/rss/search?q={urllib.parse.quote(query + f' when:{days}d')}"
           f"&hl={hl}&gl={gl}&ceid={ceid}")
    try:
        feed = feedparser.parse(url, agent="Mozilla/5.0 (skaner-xtb)")
        seen, out = set(), []
        for e in feed.entries:
            t = re.sub(r"\s+-\s+[^-]+$", "", e.get("title", "")).strip()  # obcięcie " - Źródło"
            if t and t.lower() not in seen:
                seen.add(t.lower())
                out.append((t, e.get("link", ""), e.get("published", "")))
            if len(out) >= limit:
                break
        return out
    except Exception:
        return []

_vader = None
def sentiment(title, lang):
    global _vader
    t = title.lower()
    if lang == "pl":
        s = sum(w in t for w in POS_PL) - sum(w in t for w in NEG_PL)
        return max(-1.0, min(1.0, s / 2))
    if _vader is None:
        try:
            from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer
            _vader = SentimentIntensityAnalyzer()
        except ImportError:
            _vader = False
    words = set(re.findall(r"[a-z]+", t))
    fin = (len(words & POS_EN) - len(words & NEG_EN)) / 2  # słownik finansowy (VADER nie zna "outflows" itp.)
    v = _vader.polarity_scores(title)["compound"] if _vader else 0.0
    return max(-1.0, min(1.0, 0.5 * v + 0.5 * fin))

def avg_sent(items, lang):
    return float(np.mean([sentiment(t, lang) for t, _, _ in items])) if items else 0.0

# ---------- analiza newsów przez AI (Claude) – włącza się, gdy ustawiony jest klucz ANTHROPIC_API_KEY ----------
_llm = None
LLM_MODEL = os.environ.get("SKANER_MODEL", "claude-haiku-5-5")

def llm_available():
    global _llm
    if _llm is None:
        _llm = False
        kf = os.path.join(HERE, "klucz_api.txt")  # alternatywa dla zmiennej środowiskowej
        if not os.environ.get("ANTHROPIC_API_KEY") and os.path.exists(kf):
            key = open(kf, encoding="utf-8-sig").read().strip()
            if key.startswith("sk-"):
                os.environ["ANTHROPIC_API_KEY"] = key
        if os.environ.get("ANTHROPIC_API_KEY"):
            try:
                import anthropic
                _llm = anthropic.Anthropic()
            except ImportError:
                print("  (jest klucz API, ale brak biblioteki 'anthropic' – pip install anthropic)")
    return bool(_llm)

def llm_news(name, kind, items, macro_context="", dane=""):
    """AI czyta nagłówki i ocenia wpływ na cenę w horyzoncie ~miesiąca.
    Zwraca (ocena -1..1, pewność 0..1, podsumowanie po polsku) albo None przy błędzie."""
    if not items or not llm_available():
        return None
    heads = "\n".join(f"- {t} ({p[:16]})" for t, _, p in items[:12])
    prompt = (
        f"Jesteś doświadczonym analitykiem rynków finansowych. Instrument: {name} ({kind}).\n"
        f"Nagłówki z ostatnich 7 dni:\n{heads}\n"
        + (f"\nTło rynkowe: {macro_context}\n" if macro_context else "")
        + (f"\nDane o instrumencie: {dane}\n" if dane else "") +
        "\nOceń, jak te wiadomości (w kontekście danych o instrumencie) wpływają na szansę WZROSTU ceny "
        "w ciągu ok. miesiąca. Zwróć uwagę na zbliżającą się publikację wyników i na to, czy wycena już "
        "uwzględnia dobre wiadomości. "
        "Odróżnij fakty istotne (wyniki, prognozy, regulacje, kary, przejęcia, decyzje banków centralnych, "
        "podaż/popyt) od szumu i clickbaitu. Uwzględnij, że rynek mógł już zareagować na starsze wiadomości. "
        "Odpowiedz WYŁĄCZNIE w JSON: {\"ocena\": liczba od -1 (bardzo negatywne) do 1 (bardzo pozytywne), "
        "\"pewnosc\": liczba od 0 do 1, \"podsumowanie\": \"1-2 zdania po polsku: co się dzieje i dlaczego to ważne\"}")
    for attempt in range(2):
        try:
            msg = _llm.messages.create(model=LLM_MODEL, max_tokens=300,
                                       messages=[{"role": "user", "content": prompt}])
            txt = "".join(getattr(b, "text", "") for b in msg.content)
            d = json.loads(re.search(r"\{.*\}", txt, re.S).group(0))
            return (max(-1.0, min(1.0, float(d.get("ocena", 0)))),
                    max(0.0, min(1.0, float(d.get("pewnosc", 0.5)))),
                    str(d.get("podsumowanie", "")).strip())
        except Exception as e:
            if attempt == 1:
                print(f"  ! analiza AI nie powiodła się dla {name}: {type(e).__name__}")
            time.sleep(2)
    return None

def news_score(name, kind, items, lang, macro_context="", dane=""):
    """Najpierw AI (jeśli dostępne), w razie braku – słownikowy wydźwięk nagłówków."""
    r = llm_news(name, kind, items, macro_context, dane)
    if r:
        score, conf, summary = r
        return score * (0.5 + 0.5 * conf), summary, "AI"
    return avg_sent(items, lang), "", "słownik"

def log_news(path, rows):
    """Zapisuje codzienne oceny newsów + kursy – po kilku miesiącach da się sprawdzić, ile newsy naprawdę ważą."""
    try:
        df = pd.DataFrame(rows)
        if os.path.exists(path):  # inny układ kolumn (starsza wersja skanera) -> odkładamy stary plik
            with open(path, encoding="utf-8-sig") as fh:
                if fh.readline().strip().split(";") != list(df.columns):
                    os.replace(path, path.replace(".csv", f"_stary_{dt.datetime.now():%Y%m%d%H%M}.csv"))
        df.to_csv(path, mode="a", header=not os.path.exists(path), index=False, encoding="utf-8-sig", sep=";")
    except Exception:
        pass

def fear_greed():
    try:
        with urllib.request.urlopen("https://api.alternative.me/fng/?limit=1", timeout=10) as r:
            d = json.load(r)["data"][0]
        return int(d["value"]), d["value_classification"]
    except Exception:
        return None, None

_SUFFIXES = r"\b(S\.?A\.?|SE|AG|Inc\.?|Corp\.?|Corporation|plc|N\.?V\.?|Ltd\.?|Co\.?|Holdings?|Group|Class [AB])\b"
def company_name(ytk):
    try:
        import yfinance as yf
        info = yf.Ticker(ytk).info or {}
        n = info.get("shortName") or info.get("longName")
        if n:
            n = re.sub(_SUFFIXES, "", n, flags=re.I)
            return re.sub(r"[\s,.]+$", "", re.sub(r"\s{2,}", " ", n)).strip() or ytk
    except Exception:
        pass
    return ytk

def fundamentals(ytk):
    """Dane fundamentalne i analityków (Yahoo) + najbliższa data wyników. Brakujące pola = None."""
    out = {}
    try:
        import yfinance as yf
        t = yf.Ticker(ytk)
        info = t.info or {}
    except Exception:
        return out
    g = lambda k: info.get(k) if isinstance(info.get(k), (int, float)) else None
    price = g("currentPrice") or g("regularMarketPrice")
    tgt = g("targetMeanPrice")
    out = dict(typ=info.get("quoteType"), sektor=info.get("sector"), pe=g("trailingPE"), fpe=g("forwardPE"),
               peg=g("trailingPegRatio") or g("pegRatio"), marza=g("profitMargins"), wzrost_przych=g("revenueGrowth"),
               wzrost_zysku=g("earningsGrowth"), dlug_kap=g("debtToEquity"), roe=g("returnOnEquity"),
               rek=g("recommendationMean"), rek_txt=info.get("recommendationKey"), analitycy=g("numberOfAnalystOpinions"),
               cel_potencjal=(tgt / price - 1) if tgt and price else None, short=g("shortPercentOfFloat"),
               dywidenda=(g("trailingAnnualDividendYield") if g("trailingAnnualDividendYield") is not None
                          else (g("dividendYield") / 100 if (g("dividendYield") or 0) > 0.2 else g("dividendYield"))))
    # najbliższa publikacja wyników
    nxt = None
    try:
        cal = t.calendar
        ed = cal.get("Earnings Date") if isinstance(cal, dict) else None
        if ed:
            nxt = pd.Timestamp(ed[0] if isinstance(ed, (list, tuple)) else ed)
    except Exception:
        pass
    if nxt is None and g("earningsTimestamp"):
        nxt = pd.Timestamp(int(info["earningsTimestamp"]), unit="s")
    if nxt is not None:
        nxt = nxt.tz_localize(None) if nxt.tzinfo else nxt
        days = (nxt.normalize() - pd.Timestamp.today().normalize()).days
        out["wyniki_za_dni"] = days if days >= 0 else None
    out.update(insider_analyst_options(t, us=("." not in ytk)))
    return out

def fund_score(f):
    """Prosta, ostrożna ocena fundamentów od -1 do 1 (bez kalibracji – dlatego mała waga)."""
    if not f or f.get("typ") not in (None, "EQUITY"):
        return 0.0
    s, n = 0.0, 0
    if f.get("cel_potencjal") is not None and (f.get("analitycy") or 0) >= 3:
        s += np.clip(f["cel_potencjal"] / 0.25, -1, 1); n += 1          # potencjał do ceny docelowej
    if f.get("rek") is not None:
        s += np.clip((3 - f["rek"]) / 1.5, -1, 1); n += 1                 # 1 = kupuj ... 5 = sprzedaj
    if f.get("wzrost_przych") is not None:
        s += np.clip(f["wzrost_przych"] / 0.2, -1, 1); n += 1
    if f.get("wzrost_zysku") is not None:
        s += np.clip(f["wzrost_zysku"] / 0.3, -1, 1); n += 1
    if f.get("fpe") is not None:
        s += 0.5 if 0 < f["fpe"] < 15 else (-0.5 if f["fpe"] <= 0 or f["fpe"] > 60 else 0); n += 1
    if f.get("dlug_kap") is not None and f["dlug_kap"] > 250:
        s -= 0.5; n += 1                                                   # wysokie zadłużenie
    if f.get("insider_net_pct") is not None:                               # insiderzy kupują = dobry znak
        p = f["insider_net_pct"]
        s += 0.7 if p > 0.001 else (-0.3 if p < -0.01 else 0); n += 1      # sprzedaż bywa rutynowa – słabsza waga
    up, down = f.get("podwyzki", 0) or 0, f.get("obnizki", 0) or 0
    if up + down:
        s += float(np.clip((up - down) / 3, -1, 1)); n += 1                # rewizje rekomendacji
    return float(np.clip(s / n, -1, 1)) if n else 0.0

def fund_text(f):
    if not f:
        return ""
    parts = []
    pct = lambda x: f"{x * 100:+.0f}%"
    if f.get("fpe"): parts.append(f"C/Z prognoz. {f['fpe']:.1f}")
    elif f.get("pe"): parts.append(f"C/Z {f['pe']:.1f}")
    if f.get("wzrost_przych") is not None: parts.append(f"przychody {pct(f['wzrost_przych'])} r/r")
    if f.get("wzrost_zysku") is not None: parts.append(f"zysk {pct(f['wzrost_zysku'])} r/r")
    if f.get("marza") is not None: parts.append(f"marża {f['marza'] * 100:.0f}%")
    if f.get("dlug_kap") is not None: parts.append(f"dług/kapitał {f['dlug_kap']:.0f}%")
    if f.get("cel_potencjal") is not None and f.get("analitycy"):
        rk = {"strong_buy": "mocne kupuj", "buy": "kupuj", "hold": "trzymaj", "underperform": "słabiej od rynku",
              "sell": "sprzedaj"}.get(str(f.get("rek_txt") or "").lower(), "")
        parts.append(f"cel analityków {pct(f['cel_potencjal'])} (analityków: {int(f['analitycy'])}{', ' + rk if rk else ''})")
    if f.get("short") is not None: parts.append(f"short {f['short'] * 100:.1f}%")
    if f.get("dywidenda"): parts.append(f"dywidenda {f['dywidenda'] * 100:.1f}%")
    if f.get("insider_net_pct") is not None:
        p = f["insider_net_pct"]
        parts.append("insiderzy " + ("kupują" if p > 0.001 else "sprzedają" if p < -0.001 else "bez zmian")
                     + f" ({p * 100:+.2f}% ich akcji, 6 mies.)")
    if (f.get("podwyzki") or 0) + (f.get("obnizki") or 0):
        parts.append(f"zmiany rekomendacji (60 dni): podwyżki {f.get('podwyzki', 0)}, obniżki {f.get('obnizki', 0)}")
    if f.get("pcr_vol") is not None:
        parts.append(f"opcje put/call {f['pcr_vol']:.2f}" + (f", oczekiwana zmienność {f['iv'] * 100:.0f}%/rok" if f.get("iv") else ""))
    return ", ".join(parts)

# ---------- sygnały nieoficjalne: insiderzy, analitycy, opcje, nastroje inwestorów, pozycjonowanie krypto ----------
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) skaner-xtb"}

def _get_json(url, timeout=10):
    try:
        req = urllib.request.Request(url, headers=UA)
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.load(r)
    except Exception:
        return None

def insider_analyst_options(t, us):
    """Z obiektu yf.Ticker: zakupy/sprzedaże insiderów (6 mies.), zmiany rekomendacji (60 dni), rynek opcji (USA)."""
    out = {}
    try:   # insiderzy
        ip = t.insider_purchases
        if ip is not None and len(ip):
            lab = ip.iloc[:, 0].astype(str).str.lower()
            sh = pd.to_numeric(ip.get("Shares"), errors="coerce")
            net = sh[lab.str.contains("net shares")]
            held = sh[lab.str.contains("total insider shares")]
            if len(net) and pd.notna(net.iloc[0]):
                out["insider_net"] = float(net.iloc[0])
                if len(held) and held.iloc[0]:
                    out["insider_net_pct"] = float(net.iloc[0] / held.iloc[0])
    except Exception:
        pass
    try:   # rewizje analityków
        ud = t.upgrades_downgrades
        if ud is not None and len(ud):
            idx = pd.to_datetime(ud.index).tz_localize(None) if getattr(ud.index, "tz", None) else pd.to_datetime(ud.index)
            rec = ud[idx >= pd.Timestamp.today() - pd.Timedelta(days=60)]
            act = rec.get("Action", pd.Series(dtype=str)).astype(str).str.lower()
            out["podwyzki"], out["obnizki"] = int((act == "up").sum()), int((act == "down").sum())
    except Exception:
        pass
    if us:
        try:   # opcje: stosunek put/call i oczekiwana zmienność
            exps = list(t.options or [])
            exp = next((e for e in exps if (pd.Timestamp(e) - pd.Timestamp.today()).days >= 7), exps[0] if exps else None)
            if exp:
                ch = t.option_chain(exp)
                cv, pv = ch.calls["volume"].fillna(0).sum(), ch.puts["volume"].fillna(0).sum()
                co, po = ch.calls["openInterest"].fillna(0).sum(), ch.puts["openInterest"].fillna(0).sum()
                if cv > 0:
                    out["pcr_vol"] = float(pv / cv)
                if co > 0:
                    out["pcr_oi"] = float(po / co)
                iv = pd.to_numeric(ch.calls["impliedVolatility"], errors="coerce")
                strikes = ch.calls["strike"]
                spot = getattr(t, "fast_info", {}).get("last_price") if hasattr(t, "fast_info") else None
                if spot:
                    near = iv[(strikes / spot - 1).abs() < 0.05]
                    if near.notna().any():
                        out["iv"] = float(near.median())
        except Exception:
            pass
    return out

def stocktwits(symbol):
    d = _get_json(f"https://api.stocktwits.com/api/2/streams/symbol/{urllib.parse.quote(symbol)}.json")
    if not d or "messages" not in d:
        return None
    s = [((m.get("entities") or {}).get("sentiment") or {}).get("basic") for m in d["messages"]]
    bull, bear = s.count("Bullish"), s.count("Bearish")
    return dict(n=len(d["messages"]), bull=bull, bear=bear)

def reddit(query, limit=15):
    try:
        import feedparser
        url = f"https://www.reddit.com/search.rss?q={urllib.parse.quote(query)}&sort=new&t=week"
        feed = feedparser.parse(url, agent=UA["User-Agent"])
        return [(e.get("title", ""), e.get("link", ""), e.get("updated", "")) for e in feed.entries[:limit]]
    except Exception:
        return []

def crypto_positioning(base):
    """Binance Futures (publiczne dane): funding rate i stosunek kont long/short."""
    sym = f"{base}USDT"
    out = {}
    d = _get_json(f"https://fapi.binance.com/fapi/v1/premiumIndex?symbol={sym}")
    if d and "lastFundingRate" in d:
        out["funding"] = float(d["lastFundingRate"])
    d = _get_json(f"https://fapi.binance.com/futures/data/globalLongShortAccountRatio?symbol={sym}&period=1d&limit=1")
    if d and isinstance(d, list) and d:
        out["long_short"] = float(d[-1]["longShortRatio"])
    return out

def stock_fear_greed():
    d = _get_json("https://production.dataviz.cnn.io/index/fearandgreed/graphdata")
    try:
        fg = d["fear_and_greed"]
        return int(round(float(fg["score"]))), str(fg["rating"])
    except Exception:
        return None, None

def social_signals(s, y, mkt, g, name, crypto_base=None):
    """Zbiera sygnały nieoficjalne. Zwraca (tekst dla raportu/AI, ocena -1..1, nagłówki z Reddita)."""
    parts, score, n = [], 0.0, 0
    if g == "akcje" and mkt == "US":
        st = stocktwits(y)
        if st and st["bull"] + st["bear"] >= 5:
            r = st["bull"] / (st["bull"] + st["bear"])
            parts.append(f"StockTwits: {r:.0%} byków ({st['bull'] + st['bear']} głosów)")
            score += np.clip((r - 0.6) / 0.3, -1, 1); n += 1   # 60% byków to norma na StockTwits
    rq = name if g != "krypto" else (crypto_base or name)
    rd = reddit(f'"{rq}"' if g == "akcje" and " " in rq else rq)
    if rd:
        sent = avg_sent(rd, "en")
        parts.append(f"Reddit: wątki w tym tygodniu {len(rd)} (wydźwięk {sent:+.2f})")
        score += sent; n += 1
    if g == "krypto" and crypto_base:
        pos = crypto_positioning(crypto_base)
        if "funding" in pos:
            f = pos["funding"]
            parts.append(f"funding rate {f * 100:+.3f}%/8h")
            score += float(np.clip(-f / 0.0005, -1, 1)); n += 1   # przegrzane longi = sygnał przeciwny
        if "long_short" in pos:
            ls = pos["long_short"]
            parts.append(f"konta long/short {ls:.2f}")
            score += float(np.clip(-(ls - 1.5) / 1.5, -1, 1)) * 0.5; n += 1
    return ", ".join(parts), (float(np.clip(score / n, -1, 1)) if n else 0.0), rd[:3]

# ---------- waluty, koszty, cechy przekrojowe, samokalibracja ----------
CUR = {"US": "USD", "PL": "PLN", "DE": "EUR", "FR": "EUR", "NL": "EUR", "ES": "EUR", "IT": "EUR", "BE": "EUR",
       "PT": "EUR", "FI": "EUR", "UK": "GBP", "CH": "CHF", "SE": "SEK", "DK": "DKK", "NO": "NOK", "CZ": "CZK",
       "CRYPTO": "USD", "CMD": "USD"}
IDX_CUR = {"US500": "USD", "US100": "USD", "US30": "USD", "US2000": "USD", "VIX": "USD", "DE40": "EUR",
           "EU50": "EUR", "FRA40": "EUR", "UK100": "GBP", "JP225": "JPY", "HK.CASH": "HKD", "W20": "PLN"}
LIQ_MIN = {"PLN": 500_000, "EUR": 120_000, "USD": 130_000, "GBP": 100_000, "CHF": 110_000}

def inst_currency(sym, market):
    if market == "FX":
        return None                      # para walutowa – sama jest zakładem o kurs
    if market == "IDX":
        return IDX_CUR.get(sym.upper(), "USD")
    return CUR.get(market, "USD")

def cost_pct(group, foreign, h_sessions):
    """Przybliżony koszt w % (XTB): spread, przewalutowanie 0,5% w każdą stronę dla akcji w obcej walucie,
    punkty swapowe (finansowanie overnight) dla CFD proporcjonalnie do czasu trzymania."""
    t = h_sessions / 20
    return {"akcje": 0.2 + (1.0 if foreign else 0.0), "surowce": 0.1 + 0.5 * t, "indeksy": 0.05 + 0.5 * t,
            "waluty": 0.03 + 0.1 * t, "krypto": 0.8 + 1.5 * t}[group]

def fx_series(data, cur, acct):
    if cur is None or cur == acct:
        return None
    if f"{cur}{acct}=X" in data:
        return data[f"{cur}{acct}=X"].Close
    if f"{acct}{cur}=X" in data:
        return 1 / data[f"{acct}{cur}=X"].Close
    return None

CS_COLS = ["mom_120", "mom_250", "rel_str_60", "mom_vol"]

def add_cross_sectional(F, syms):
    """Rangi na tle innych instrumentów z tej samej grupy (w danym dniu) i szerokość rynku."""
    if len(syms) < 3:
        for s in syms:
            for c in CS_COLS:
                F[s]["cs_" + c] = 0.0
            F[s]["breadth"] = 0.0
        return
    big = pd.concat({s: F[s] for s in syms}, names=["sym", "date"])
    by = big.groupby(level="date")
    for c in CS_COLS:
        big["cs_" + c] = by[c].rank(pct=True) - 0.5
    big["breadth"] = by["dist_sma200"].transform(lambda x: (x > 0).mean()) - 0.5   # % instrumentów w trendzie
    cnt = by["dist_sma200"].transform("count")
    big.loc[cnt < 3, ["cs_" + c for c in CS_COLS] + ["breadth"]] = 0.0
    for s in syms:
        F[s] = big.xs(s, level="sym")

MIN_DNI = 120   # oceny z tego samego dnia są od siebie zależne, dlatego liczą się dni, a nie wiersze

def live_check(log_path, closes, horizons, min_n=300):
    """Sprawdza, jak trafiały prognozy skanera NA ŻYWO (te z raportów, po upływie horyzontu).
    Zwraca (opis do raportu, funkcja korekty p). Korekta działa dopiero, gdy rozliczonych ocen jest >= min_n:
    mapuje surową szansę na faktyczną częstość wzrostów (monotonicznie), z ostrożnym ściąganiem do prognozy."""
    ident = lambda p: p
    if not os.path.exists(log_path):
        return "Kontrola na żywo: brak historii.", ident
    try:
        lg = pd.read_csv(log_path, sep=";", encoding="utf-8-sig").drop_duplicates(["data", "symbol"], keep="last")
    except Exception:
        return "Kontrola na żywo: nie udało się odczytać historii.", ident
    pts, dni_l = [], []
    for _, r in lg.iterrows():
        c = closes.get(r.symbol)
        if c is None or pd.isna(r.p_wzrostu):
            continue
        i = c.index.searchsorted(pd.Timestamp(r.data))
        j = i + horizons.get(r.symbol, 20)
        if i >= len(c) or j >= len(c):
            continue
        pts.append((float(r.p_wzrostu), float(c.iloc[j] > c.iloc[i]))); dni_l.append(r.data)
    n = len(pts)
    dni = len(set(dni_l))
    oldest = str(lg.data.min()) if len(lg) else "?"
    if n < 30:
        return (f"Kontrola na żywo: prognozy z raportów rozliczają się po ok. miesiącu – na razie rozliczonych {n} "
                f"(historia od {oldest}). Po {MIN_DNI} różnych dniach prognoz skaner sam poprawi swoje procenty."), ident
    a = np.array(pts)
    edges = [0, 0.45, 0.5, 0.55, 0.6, 1.01]
    opis = []
    rows = []
    for lo_, hi_ in zip(edges[:-1], edges[1:]):
        m = (a[:, 0] >= lo_) & (a[:, 0] < hi_)
        k = int(m.sum())
        if k:
            rows.append((float(a[m, 0].mean()), float(a[m, 1].mean()), k))
            opis.append(f"{lo_:.0%}–{min(hi_, 1):.0%}: obiecane śr. {a[m, 0].mean():.0%}, wyszło {a[m, 1].mean():.0%} (n={k})")
    txt = f"Kontrola na żywo ({n} rozliczonych prognoz): " + "; ".join(opis) + "."
    if n < min_n or dni < MIN_DNI:
        return txt + f" Korekta włączy się po {MIN_DNI} różnych dniach prognoz (jest {dni}).", ident
    xs = [r[0] for r in rows]
    ys = _pav([(r[1] * r[2] + r[0] * 50) / (r[2] + 50) for r in rows], [r[2] for r in rows])
    return txt + " Procenty w tym raporcie są już poprawione o te wyniki.", \
        (lambda p: float(np.clip(np.interp(p, xs, ys), 0.05, 0.95)))

def auto_weights(log_path, closes, horizons, min_n=400):
    """Uczy się z historii skanera, ile naprawdę warte są newsy, fundamenty i tło. Zwraca wagi albo None."""
    if not os.path.exists(log_path):
        return None, 0
    try:
        lg = pd.read_csv(log_path, sep=";", encoding="utf-8-sig")
        lg = lg.drop_duplicates(["data", "symbol"], keep="last")
    except Exception:
        return None, 0
    rows, dni = [], set()
    for _, r in lg.iterrows():
        c = closes.get(r.symbol)
        if c is None:
            continue
        i = c.index.searchsorted(pd.Timestamp(r.data))
        j = i + horizons.get(r.symbol, 20)
        if i >= len(c) or j >= len(c):
            continue
        pt = min(max(float(r.p_techniczne), 0.01), 0.99)
        soc = r.get("spolecznosc", 0); dni.add(r.data)
        rows.append([math.log(pt / (1 - pt)), r.newsy, r.get("fundamenty", 0) or 0, r.tlo,
                     0.0 if pd.isna(soc) else soc, float(c.iloc[j] > c.iloc[i])])
    if len(rows) < min_n or len(dni) < MIN_DNI:
        return None, len(rows)
    a = np.array(rows, dtype=float)
    m = Logit().fit(a[:, :5], a[:, 5], l2=1.0, iters=800)
    beta = m.w[1:] / m.sd                                   # współczynniki w jednostkach oryginalnych
    return dict(news=float(np.clip(beta[1] * 0.25, 0, 0.15)), fund=float(np.clip(beta[2] * 0.25, 0, 0.10)),
                bg=float(np.clip(beta[3] * 0.25, 0, 0.06)), soc=float(np.clip(beta[4] * 0.25, 0, 0.08))), len(rows)

def corr_warnings(res, data, mapping, top=12, thr=0.75):
    sub = res[res.grupa != "waluty"].sort_values("p_wzrostu", ascending=False).head(top)
    rets = {}
    for s in sub.symbol:
        y = mapping[s][0]
        if y in data:
            rets[s] = data[y].Close.pct_change().iloc[-130:]
    if len(rets) < 2:
        return []
    cm = pd.DataFrame(rets).corr(min_periods=60)
    out = []
    keys = list(cm.columns)
    for i in range(len(keys)):
        for j in range(i + 1, len(keys)):
            v = cm.iloc[i, j]
            if pd.notna(v) and v >= thr:
                out.append(f"{keys[i]} i {keys[j]} (korelacja {v:.2f})")
    return out

def publish_extras(args, path, res):
    """Wersja na telefon: index.html (najnowszy raport), archiwum, ikona i manifest (aplikacja na ekranie głównym),
    sprzątanie starych raportów i powiadomienie push przez ntfy."""
    import shutil, glob
    out = args.out
    shutil.copyfile(path, os.path.join(out, "index.html"))
    icon_src = os.path.join(HERE, "ikona.png")
    if os.path.exists(icon_src) and os.path.abspath(icon_src) != os.path.abspath(os.path.join(out, "ikona.png")):
        shutil.copyfile(icon_src, os.path.join(out, "ikona.png"))
    with open(os.path.join(out, "manifest.json"), "w", encoding="utf-8") as fh:
        json.dump({"name": "Skaner XTB", "short_name": "Skaner XTB", "start_url": "./index.html", "display": "standalone",
                   "background_color": "#ffffff", "theme_color": "#0b5cad",
                   "icons": [{"src": "ikona.png", "sizes": "512x512", "type": "image/png"}]}, fh, ensure_ascii=False)
    reps = sorted(glob.glob(os.path.join(out, "raport_*.html")), reverse=True)
    for old in reps[args.zachowaj:]:
        for f in (old, old.replace("raport_", "ranking_").replace(".html", ".csv")):
            try:
                os.remove(f)
            except OSError:
                pass
    reps = reps[:args.zachowaj]
    items = "".join(f"<li><a href='{os.path.basename(r)}'>{os.path.basename(r)[7:-5].replace('_', ' ')}</a></li>" for r in reps)
    with open(os.path.join(out, "archiwum.html"), "w", encoding="utf-8") as fh:
        fh.write("<!DOCTYPE html><html lang='pl'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,"
                 "initial-scale=1'><link rel='manifest' href='manifest.json'><meta name='wersja' content='" + str(int(time.time())) + "'><title>Archiwum – Skaner XTB</title></head>"
                 "<body style='font:16px system-ui;margin:16px'><h1>Archiwum raportów</h1><p><a href='index.html'>"
                 f"← najnowszy</a></p><p style='font-size:18px'><b>{INNY_LINK}</b></p><ul>{items}</ul>{ODSWIEZ_JS}</body></html>")
    if args.ntfy:
        best = res.sort_values("p_wzrostu", ascending=False).head(6)
        body = "\n".join(f"{r.symbol}: {r.p_wzrostu:.0%} ({r.p_min:.0%}-{r.p_max:.0%})" + (f" ⚠ {r.wyniki}" if r.wyniki else "")
                          for _, r in best.iterrows())
        headers = {"Title": "Skaner XTB - najlepsze okazje", "Tags": "chart_with_upwards_trend", "Priority": "default"}
        if args.url_raportu:
            headers["Click"] = args.url_raportu
        try:
            req = urllib.request.Request(f"https://ntfy.sh/{urllib.parse.quote(args.ntfy)}", data=body.encode("utf-8"),
                                         headers=headers, method="POST")
            urllib.request.urlopen(req, timeout=15).read()
            print("Wysłano powiadomienie na telefon (ntfy).")
        except Exception as ex:
            print(f"  ! nie udało się wysłać powiadomienia: {type(ex).__name__}")


# ---------- główny przebieg ----------
def run(args):
    syms = []
    for line in open(args.watchlist, encoding="utf-8-sig"):
        s = line.split("#")[0].strip()
        if s and s.upper() not in [x.upper() for x in syms]:
            syms.append(s)
    acct = args.waluta_konta.upper()
    mapping = {s: xtb_to_yahoo(s) for s in syms}
    markets = {m for _, m in mapping.values()}
    bench_cands = [t for m in markets for t in BENCH.get(m, ["SPY"])]
    curs = {inst_currency(s, m) for s, (_, m) in mapping.items()} - {None, acct}
    fx_t = [f"{c}{acct}=X" for c in sorted(curs)]
    print(f"Pobieram notowania: {len(syms)} instrumentów + indeksy, dane makro i kursy walut (konto w {acct})…")
    data = download(list(dict.fromkeys([y for y, _ in mapping.values()] + bench_cands + MACRO_T + fx_t)), args.years)
    for c in curs:   # brak bezpośredniego kursu – próbujemy odwrotnego
        if f"{c}{acct}=X" not in data:
            alt = download([f"{acct}{c}=X"], args.years)
            data.update(alt)
            if not alt:
                print(f"  ! brak kursu {c}/{acct} – zwroty w {c} bez przeliczenia na {acct}")
    tmarket = {y: m for y, m in mapping.values()}
    for t in list(data):   # niedokończone dzisiejsze świece precz
        m = tmarket.get(t) or ("FX" if t.endswith("=X") else "CRYPTO" if t.endswith("-USD") else "IDX")
        data[t] = drop_partial(data[t], m)
    mac = macro_frame(data)
    if mac.empty:
        print("  (brak danych makro – model bez VIX/rentowności/dolara)")

    bench = {}
    for m in markets:
        got = next((data[t].Close for t in BENCH.get(m, ["SPY"]) if t in data), None)
        if got is None:
            members = [data[y].Close for y, mm in mapping.values() if mm == m and y in data]
            if members:
                rets = pd.concat([c.pct_change() for c in members], axis=1).mean(axis=1).fillna(0)
                got = (1 + rets).cumprod()
                print(f"  (indeks dla rynku {m} niedostępny – używam średniej instrumentów z listy)")
        bench[m] = got

    H = args.horizon
    F, meta = {}, {}
    for s, (y, m) in mapping.items():
        if y not in data:
            continue
        g = group_of(m)
        h = horizon_for(g, H)
        df = data[y]
        cur = inst_currency(s, m)
        fx = fx_series(data, cur, acct)
        conv = df.Close if fx is None else df.Close * fx.reindex(df.index).ffill().bfill()
        cost = cost_pct(g, cur is not None and cur != acct and g == "akcje", H) * args.koszty / 100
        f = features(df, bench[m] if bench[m] is not None else df.Close * 0 + 1, mac)
        fwd = conv.shift(-h)
        r = (fwd / conv - 1).clip(-0.9, 3) - cost                   # zwrot w walucie konta po kosztach
        f["y"] = np.where(fwd.isna(), np.nan, (r > 0).astype(float))
        f["r"] = r
        F[s] = f
        meta[s] = dict(g=g, h=h, cur=cur, fx=fx, cost=cost, df=df, conv=conv)
    if not F:
        sys.exit("Brak danych – sprawdź symbole w watchlist.txt i połączenie z internetem.")
    for g, _ in GROUP_TITLES:
        add_cross_sectional(F, [s for s in F if meta[s]["g"] == g])
    feats = [c for c in next(iter(F.values())).columns if c not in ("y", "r")]

    models = {}
    for g, _ in GROUP_TITLES:
        frames = [F[s] for s in F if meta[s]["g"] == g]
        if frames:
            models[g] = train_group(frames, feats, horizon_for(g, H), g.upper())
    # drugi horyzont (ok. pół roku) – tylko akcje/ETF-y i indeksy
    modele2 = {}
    for g in ("akcje", "indeksy") if len(F) <= 400 else ():   # przy pełnym skanie zabrakłoby pamięci
        fr2 = []
        for s in F:
            mt = meta[s]
            if mt["g"] != g:
                continue
            koszt2 = cost_pct(g, mt["cur"] is not None and mt["cur"] != acct and g == "akcje", H2) * args.koszty / 100
            r2 = (mt["conv"].shift(-H2) / mt["conv"] - 1).clip(-0.9, 3) - koszt2
            f2 = F[s].copy(); f2["r"] = r2; f2["y"] = np.where(r2.isna(), np.nan, (r2 > 0).astype(float))
            fr2.append(f2)
        if fr2:
            modele2[g] = train_group(fr2, feats, H2, g.upper() + " PÓŁ ROKU")

    # wagi newsów/fundamentów: z historii skanera (jeśli wystarczy danych), inaczej ostrożne domyślne
    os.makedirs(args.out, exist_ok=True)
    log_path = os.path.join(args.out, "historia_newsow.csv")
    W, WF, WB, WS = args.waga_newsow, args.waga_fundamentow, 0.4 * args.waga_newsow, args.waga_spolecznosci
    aw, n_matured = auto_weights(log_path, {s: meta[s]["df"].Close for s in meta}, {s: meta[s]["h"] for s in meta})
    live_txt, live_fix = live_check(log_path, {s: meta[s]["df"].Close for s in meta}, {s: meta[s]["h"] for s in meta})
    print(live_txt)
    if aw and not args.bez_auto_wag:
        W, WF, WB, WS = aw["news"], aw["fund"], aw["bg"], aw["soc"]
        wagi_info = (f"Wagi wyliczone z Twojej historii ({n_matured} rozliczonych ocen): newsy ±{W*100:.1f} pp, "
                     f"fundamenty ±{WF*100:.1f} pp, tło ±{WB*100:.1f} pp, nastroje inwestorów ±{WS*100:.1f} pp.")
    else:
        wagi_info = (f"Wagi domyślne (newsy ±{W*100:.0f} pp, fundamenty ±{WF*100:.0f} pp, tło ±{WB*100:.0f} pp, "
                     f"nastroje inwestorów ±{WS*100:.0f} pp). "
                     f"Historia: {n_matured} rozliczonych ocen – po {MIN_DNI} różnych dniach skaner sam wyliczy, ile newsy naprawdę ważą.")
    wagi_info += " " + live_txt
    print(wagi_info)

    print("Pobieram i analizuję newsy…" + (f" (analiza AI: {LLM_MODEL})" if not args.no_news and llm_available()
                                            else " (analiza słownikowa – dla analizy AI dodaj klucz_api.txt)"))
    macro = [] if args.no_news else (news_for("stock market Fed inflation economy", "en", 10)
                                     + news_for("ECB euro economy markets", "en", 5)
                                     + news_for("giełda GPW WIG20 gospodarka", "pl", 8))
    sfg_val, sfg_txt = (None, None) if args.no_social else stock_fear_greed()
    sfg_ctx = f"CNN Fear & Greed (akcje USA) = {sfg_val} ({sfg_txt})." if sfg_val is not None else ""
    macro_sent, macro_sum, _ = news_score("rynki światowe (akcje, stopy procentowe, gospodarka)", "tło makro", macro, "en", sfg_ctx) if macro else (0.0, "", "")
    has = {g: any(meta[s]["g"] == g for s in meta) for g, _ in GROUP_TITLES}
    cmacro = [] if args.no_news or not has["krypto"] else news_for("bitcoin crypto market ETF regulation", "en", 15)
    fg_val, fg_txt = fear_greed() if has["krypto"] else (None, None)
    fg_ctx = f"Crypto Fear & Greed = {fg_val} ({fg_txt})." if fg_val is not None else ""
    cmacro_sent, cmacro_sum, _ = news_score("rynek kryptowalut", "krypto – tło", cmacro, "en", fg_ctx) if cmacro else (0.0, "", "")
    mmacro = [] if args.no_news or not has["surowce"] else news_for("gold silver commodities dollar outlook", "en", 12)
    mmacro_sent, mmacro_sum, _ = news_score("metale i surowce", "surowce – tło", mmacro, "en") if mmacro else (0.0, "", "")
    bg_sent = {"krypto": cmacro_sent, "surowce": mmacro_sent}
    bg_ctx = {"krypto": cmacro_sum or fg_ctx, "surowce": mmacro_sum}
    kinds = {"akcje": "akcja/ETF", "surowce": "surowiec/metal", "indeksy": "indeks giełdowy",
             "waluty": "para walutowa", "krypto": "kryptowaluta"}
    news_log, out = [], []
    today = pd.Timestamp.today().normalize()

    for s, f in F.items():
        mt = meta[s]; g = mt["g"]; df = mt["df"]
        row = f.iloc[-1]
        crypto = g == "krypto"
        model, st = models[g]
        if row[feats].isna().any():
            miss = [c for c in feats if pd.isna(row[c])]
            print(f"  ! {s}: brak wskaźników ({', '.join(miss)}) – pomijam")
            continue
        p_raw, p_tech, lo, hi, er = predict_one(model, st, row[feats].values.astype(float))
        p_pol = predict_one(*modele2[g], row[feats].values.astype(float))[1] if g in modele2 else float("nan")
        y, mkt = mapping[s]
        if s.upper() in OTHER:
            q = OTHER[s.upper()][2]; name = q
            lang = "pl" if "złoty" in q else "en"
        elif crypto:
            name = CRYPTO_NAMES.get(y.split("-")[0], y.split("-")[0])
            q, lang = f"{name} crypto", "en"
        else:
            name = y if args.no_names else company_name(y)
            lang = "pl" if mkt == "PL" else "en"
            q = (f'"{name}" {y} stock' if mkt == "US" else f'"{name}"') if name != y else y.split(".")[0] + (" akcje" if lang == "pl" else " stock")
        fund = fundamentals(y) if g == "akcje" and not args.no_fund else {}
        fs, ftxt = fund_score(fund), fund_text(fund)
        # ostrzeżenia
        warns = []
        days = fund.get("wyniki_za_dni")
        if days is not None and days <= horizon_for(g, H) * 1.45:
            warns.append(f"wyniki za {days} dni")
        stale = (today - df.index[-1]).days
        if stale > 6:
            warns.append(f"brak notowań od {stale} dni")
        if g == "akcje" and df.Volume.iloc[-20:].sum() > 0:
            turn = float((df.Close * df.Volume).iloc[-20:].mean()) / (100 if mkt == "UK" else 1)
            if mt["fx"] is not None:
                turn *= float(mt["fx"].dropna().iloc[-1])
            if turn < LIQ_MIN.get(acct, 120_000):
                warns.append(f"niska płynność (~{turn:,.0f} {acct}/dzień)".replace(",", " "))
        soc_txt, soc, rd = ("", 0.0, []) if args.no_social else social_signals(
            s, y, mkt, g, name, y.split("-")[0] if crypto else None)
        last = float(df.Close.iloc[-1])
        dane = (f"RSI {(row.rsi + 0.5) * 100:.0f}; zmiana 3 mies. {row.mom_60:+.0%}; "
                f"{'powyżej' if row.dist_sma200 > 0 else 'poniżej'} średniej 200-dniowej; {row.from_high:+.0%} od szczytu 52 tyg.; "
                f"siła trendu ADX {row.adx * 100:.0f}; model techniczno-makro daje P(zysk po kosztach)={p_tech:.0%}"
                + (f"; fundamenty: {ftxt}" if ftxt else "") + (f"; nieoficjalne: {soc_txt}" if soc_txt else "")
                + (f"; wątki z Reddita: {' | '.join(t for t, _, _ in rd)}" if rd else "")
                + (f"; UWAGA: {', '.join(warns)}" if warns else ""))
        items = [] if args.no_news else news_for(q, lang)
        ctx = bg_ctx.get(g) or macro_sum
        ns, summary, how = news_score(f"{name} [{s}]", kinds[g], items, lang, ctx, dane) if items else (0.0, "", "–")
        ms = bg_sent.get(g, macro_sent)
        if how == "AI":   # AI oceniło newsy razem z fundamentami i nastrojami – nie liczymy ich drugi raz
            adj = (W + (WF if ftxt else 0) + (WS if soc_txt else 0)) * ns + WB * ms
        else:
            adj = W * ns + WF * fs + WS * soc + WB * ms
        p_przed = min(0.95, max(0.05, p_tech + adj))
        p = live_fix(p_przed)
        adj += p - p_przed
        lo, hi = min(0.99, max(0.0, lo + adj)), min(1.0, max(0.01, hi + adj))
        news_log.append(dict(data=today.date().isoformat(), symbol=s, kurs=last, newsy=round(ns, 3),
                             fundamenty=round(fs, 3), tlo=round(ms, 3), spolecznosc=round(soc, 3), metoda=how,
                             p_techniczne=round(p_tech, 3), p_wzrostu=round(p_przed, 3)))
        out.append(dict(p_pol_roku=round(p_pol, 3), grupa=g, symbol=s, nazwa=name, kurs=round(last, 6 if last < 1 else 2),
                        data=df.index[-1].strftime("%Y-%m-%d"), p_wzrostu=round(p, 3),
                        p_min=round(lo, 3), p_max=round(hi, 3), p_techniczne=round(p_tech, 3),
                        newsy=round(ns, 2), rsi=round((row.rsi + 0.5) * 100, 1), mom_3m=round(row.mom_60 * 100, 1),
                        nad_sma200=bool(row.dist_sma200 > 0), od_szczytu=round(row.from_high * 100, 1),
                        zmiennosc_atr=round(row.atr_pct * 100, 2),
                        stop_2atr=round(last * (1 - 2 * row.atr_pct), 6 if last < 1 else 2),
                        cel_3atr=round(last * (1 + 3 * row.atr_pct), 6 if last < 1 else 2),
                        oczek_zwrot=round(er * 100, 1) if not math.isnan(er) else None,
                        koszt=round(mt["cost"] * 100, 2), waluta=mt["cur"] or "–",
                        adx=round(row.adx * 100), fundamenty=ftxt, ocena_fund=round(fs, 2),
                        nieoficjalne=soc_txt, ocena_nastrojow=round(soc, 2),
                        wyniki=", ".join(warns), analiza_newsow=summary, naglowki=items[:4]))
    if not out:
        sys.exit("Żaden instrument nie ma kompletnych danych.")
    log_news(log_path, news_log)
    res = pd.DataFrame(out).sort_values(["grupa", "p_wzrostu"], ascending=[True, False])
    corr = corr_warnings(res, data, mapping)
    stamp = dt.datetime.now().strftime("%Y-%m-%d_%H%M")
    res.drop(columns="naglowki").to_csv(os.path.join(args.out, f"ranking_{stamp}.csv"),
                                        index=False, encoding="utf-8-sig", sep=";", decimal=",")
    path = os.path.join(args.out, f"raport_{stamp}.html")
    write_html(path, res, models, H, dict(macro=macro, macro_sent=macro_sent, cmacro=cmacro,
                                          cmacro_sent=cmacro_sent, mmacro=mmacro, mmacro_sent=mmacro_sent,
                                          fg=(fg_val, fg_txt), sums=dict(macro=macro_sum, krypto=cmacro_sum,
                                                                         surowce=mmacro_sum),
                                          W=W, WF=WF, WB=WB, acct=acct, wagi=wagi_info, corr=corr,
                                          sfg=(sfg_val, sfg_txt)))
    cols = ["symbol", "p_wzrostu", "p_min", "p_max", "oczek_zwrot", "newsy", "rsi", "wyniki"]
    for g, _ in GROUP_TITLES:
        sub = res[res.grupa == g]
        if len(sub):
            print(f"\nTOP {g.upper()}:")
            print(sub.head(10)[cols].to_string(index=False))
    if corr:
        print("\nUwaga – podobnie zachowujące się pozycje w czołówce: " + "; ".join(corr))
    publish_extras(args, path, res)
    print(f"\nRaport: {path}")
    if not args.no_open:
        try:
            import webbrowser
            webbrowser.open("file://" + os.path.abspath(path))
        except Exception:
            pass
    return res

def write_html(path, res, models, H, ctx):
    e = html.escape
    def color(p):
        return "#1a7f37" if p >= 0.58 else "#9a6700" if p >= 0.5 else "#cf222e"
    def links(items):
        return "".join(f'<li><a href="{e(l)}" target="_blank">{e(t)}</a></li>' for t, l, _ in items)
    def fmt(x, f):
        return "–" if x is None or (isinstance(x, float) and math.isnan(x)) else format(x, f)
    sections = []
    for g, title in GROUP_TITLES:
        sub = res[res.grupa == g]
        if not len(sub):
            continue
        st = models[g][1]
        h = horizon_for(g, H)
        unit = "dni" if g == "krypto" else "sesji"
        def card(r):
            td = lambda lab, v, cls="": f"<td data-l='{lab}' class='{cls}'>{v}</td>"
            return ("<tr>"
                    + td("", f"<b>{e(r.symbol)}</b><br><small>{e(str(r.nazwa))} · {r.data}</small>", "name")
                    + td("Szansa zysku", f"<span style='color:{color(r.p_wzrostu)};font-weight:700;font-size:17px'>"
                         f"{r.p_wzrostu:.0%}</span><br><small>{r.p_min:.0%}–{r.p_max:.0%}</small>", "prob")
                    + td("Szansa zysku za pół roku", "–" if pd.isna(r.p_pol_roku) else f"<b>{r.p_pol_roku:.0%}</b>")
                    + td("Sama technika", f"{r.p_techniczne:.0%}", "opt") + td("Newsy", f"{r.newsy:+.2f}")
                    + td("RSI", r.rsi, "opt") + td("3 mies.", f"{r.mom_3m:+.1f}%")
                    + td("Nad SMA200", "tak" if r.nad_sma200 else "nie", "opt") + td("Od szczytu 52t", f"{r.od_szczytu:.1f}%", "opt")
                    + td("Zmienność dzienna", f"{r.zmiennosc_atr}%", "opt")
                    + td("Oczek. zwrot", "–" if pd.isna(r.oczek_zwrot) else format(r.oczek_zwrot, "+.1f") + "%")
                    + td("Kurs / stop / cel", f"{r.kurs} <small>{e(str(r.waluta))}</small><br><small>stop {r.stop_2atr} · "
                         f"cel {r.cel_3atr} · koszt ~{r.koszt}%</small>")
                    + td("", "<br>".join(x for x in [
                             f"<span class=warn>⚠ {e(r.wyniki)}</span>" if r.wyniki else "",
                             f"<b>{e(r.analiza_newsow)}</b>" if r.analiza_newsow else "",
                             f"<small>{e(r.fundamenty)}</small>" if r.fundamenty else "",
                             f"<small><i>{e(r.nieoficjalne)}</i></small>" if r.nieoficjalne else ""] if x)
                         + (f"<details><summary>Nagłówki</summary><ul>{links(r.naglowki)}</ul></details>" if r.naglowki else ""), "news")
                    + "</tr>")
        trs = "".join(card(r) for _, r in sub.iterrows())
        calib = st.get("calib") or []
        ctab = ("<table class=cal><tr><th>model wskazywał</th>" + "".join(f"<td>{c['raw']:.0%}</td>" for c in calib)
                + "</tr><tr><th>rzeczywiście zarabiało</th>" + "".join(f"<td>{c['obs']:.0%}</td>" for c in calib)
                + "</tr><tr><th>liczba przypadków</th>" + "".join(f"<td>{c['n']}</td>" for c in calib) + "</tr></table>") if calib else ""
        sections.append(f"""<h2 id="{g}">{title}</h2>
<details class="box"><summary><b>Jak bardzo ufać liczbom</b> (AUC {fmt(st['auc'], '.3f')}, zaufanie {st['shrink']:.0%})</summary> – test kroczący na {st.get('folds', 0)} okresach, których model nie widział:
AUC = {fmt(st['auc'], '.3f')} (0,5 = rzut monetą). Najlepsze 20% sygnałów dało zysk po kosztach w {fmt(st['top'], '.0%')} przypadków
w ciągu {h} {unit}, przy średniej {fmt(st.get('base_test', st['base']), '.0%')} dla wszystkich; średnio {fmt(st['ret_top'], '+.1%')} vs {fmt(st['ret_all'], '+.1%')} dla wszystkich.
Brier: model {fmt(st['brier'], '.4f')} vs stała {fmt(st['brier0'], '.4f')} (niżej = lepiej). Wybrany model: {st['kind']}.
Zaufanie do modelu: <b>{st['shrink']:.0%}</b> – tyle z różnic między instrumentami potwierdziło się na późniejszych danych. Przy 0% model nie umie odróżnić lepszych od gorszych i wszystkie dostają tę samą, średnią szansę.
{('<br>Kalibracja (prawdopodobieństwa poprawiane tak, by zgadzały się z historią):' + ctab) if ctab else ''}</details>
<table class="main"><tr class="hdr"><th>Instrument</th><th>P(zysk po kosztach za {h} {unit}, w {ctx['acct']})<br><small>90% przedział</small></th><th>Za pół roku</th><th>sama AT</th><th>Newsy</th><th>RSI</th>
<th>3 mies.</th><th>Nad SMA200</th><th>Od szczytu 52t</th><th>Zmienność dzienna</th><th>Oczek. zwrot (mediana)</th>
<th>Kurs / stop / cel</th><th>Wyniki, analiza newsów, fundamenty</th></tr>
{trs}</table>""")
    fg_val, fg_txt = ctx["fg"]
    fg = f"<p><b>Crypto Fear &amp; Greed:</b> {fg_val} ({e(fg_txt)}) – 0 = skrajny strach, 100 = skrajna chciwość.</p>" if fg_val is not None else ""
    crypto_news = (f"<h2>Newsy krypto (wydźwięk {ctx['cmacro_sent']:+.2f})</h2>{fg}{('<p><b>' + e(ctx['sums']['krypto']) + '</b></p>') if ctx['sums']['krypto'] else ''}<ul>{links(ctx['cmacro'])}</ul>"
                   if ctx["cmacro"] or fg else "")
    metals_news = (f"<h2>Newsy: metale i surowce (wydźwięk {ctx['mmacro_sent']:+.2f})</h2>{('<p><b>' + e(ctx['sums']['surowce']) + '</b></p>') if ctx['sums']['surowce'] else ''}<ul>{links(ctx['mmacro'])}</ul>"
                   if ctx["mmacro"] else "")
    # najlepsze okazje ze wszystkich grup (na górę – na telefonie widać je od razu)
    best = res[res.p_wzrostu > res.p_techniczne.median()].sort_values("p_wzrostu", ascending=False).head(8)
    top_html = "".join(
        f"<li><a href='#{r.grupa}'><b>{e(r.symbol)}</b></a> – <b style='color:{color(r.p_wzrostu)}'>{r.p_wzrostu:.0%}</b> "
        f"<small>({r.p_min:.0%}–{r.p_max:.0%}{', ⚠ ' + e(r.wyniki) if r.wyniki else ''})</small>"
        f"{('<br><small>' + e(r.analiza_newsow) + '</small>') if r.analiza_newsow else ''}</li>" for _, r in best.iterrows())
    ak = res[res.grupa == "akcje"].p_wzrostu
    brak_okazji = ("<p><b>Dziś skaner nie widzi wyraźnej okazji wśród akcji.</b> Różnice między spółkami są mniejsze niż margines "
                   "błędu, więc kolejność na liście niewiele znaczy.</p>") if len(ak) > 5 and ak.quantile(0.95) - ak.median() < 0.02 else ""
    nav = " · ".join(f"<a href='#{g}'>{t}</a>" for g, t in GROUP_TITLES if (res.grupa == g).any())
    doc = f"""<!DOCTYPE html><html lang="pl"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><meta name="theme-color" content="#0b5cad">
<link rel="manifest" href="manifest.json"><link rel="apple-touch-icon" href="ikona.png"><link rel="icon" href="ikona.png">
<meta name="wersja" content="{int(time.time())}"><meta name="apple-mobile-web-app-capable" content="yes"><meta name="apple-mobile-web-app-title" content="Skaner XTB">
<title>Skaner XTB {dt.datetime.now():%Y-%m-%d}</title>
<style>body{{font:14px system-ui,-apple-system,Segoe UI,sans-serif;margin:24px;color:#1f2328}}table{{border-collapse:collapse;width:100%}}
td,th{{border-bottom:1px solid #ddd;padding:6px;vertical-align:top;text-align:left}}th{{background:#f6f8fa;position:sticky;top:0}}
ul{{margin:0;padding-left:16px}}small{{color:#666}}a{{color:#0969da}}.box{{background:#f6f8fa;padding:12px;border-radius:8px;margin:12px 0}}
.warn{{color:#cf222e;font-weight:700}}.warnbox{{background:#fff1f0}}.cal td,.cal th{{padding:2px 6px;font-size:12px;border:0}}
.top li{{margin:6px 0}}nav{{margin:8px 0 16px}}summary{{cursor:pointer}}
@media (max-width:760px){{
 body{{margin:10px;font-size:15px}} h1{{font-size:20px}} h2{{font-size:18px;margin-top:28px}}
 table.main thead,table.main tr.hdr{{display:none}}
 table.main,table.main tbody,table.main tr,table.main td{{display:block;width:auto}}
 table.main tr{{border:1px solid #ddd;border-radius:10px;margin:10px 0;padding:8px 10px;box-shadow:0 1px 2px #0001}}
 table.main td{{border:0;padding:3px 0}}
 table.main td[data-l]:not([data-l=""])::before{{content:attr(data-l) ": ";color:#666;font-size:13px}}
 table.main td.opt{{display:none}} table.main td.prob{{font-size:16px}}
 .cal{{display:block;overflow-x:auto}}
}}</style></head><body>
<h1>Skaner XTB – {dt.datetime.now():%Y-%m-%d %H:%M}</h1><p><small>{scan_label()} · wskaźniki z zamkniętych sesji, newsy i nastroje bieżące</small></p>
<nav>{nav} · <a href="archiwum.html">Archiwum</a> · {INNY_LINK}</nav>
<div class="box" style="background:#eef6ff;border:2px solid #3b82f6;font-size:17px;text-align:center"><b>{INNY_LINK}</b></div>{ODSWIEZ_JS}
{('<div class="box warnbox"><b>Uwaga – w czołówce są pozycje, które zachowują się bardzo podobnie</b> (kupując obie, w praktyce podwajasz to samo ryzyko): ' + e('; '.join(ctx['corr'])) + '</div>') if ctx['corr'] else ''}
<div class="box top"><b>Najwyższa szansa zysku teraz</b> (wszystkie grupy):{brak_okazji}<ol>{top_html}</ol></div>
<details class="box"><summary><b>Jak czytać raport</b></summary>
<p><b>Szansa zysku</b> = skalibrowana szansa, że na końcu horyzontu będziesz na plusie w {ctx['acct']} <b>po kosztach XTB</b>
(spread, przewalutowanie 0,5% w każdą stronę dla akcji w obcej walucie, punkty swapowe CFD). Pod spodem 90% przedział niepewności
– im węższy, tym więcej podobnych przypadków w historii.<br><b>Szansa za pół roku</b> liczona jest tak samo, ale dla ok. 120 sesji. Jest wyższa głównie dlatego, że akcje w długim terminie częściej rosły, a na liście są spółki, które dotąd dobrze sobie radziły.<br>{e(ctx['wagi'])}<br>
Zielone ≥ 58%, żółte 50–58%, czerwone &lt; 50%. <b>Oczek. zwrot</b> = typowa (mediana) zmiana ceny w horyzoncie
dla podobnych sygnałów w teście. <b>Stop</b> = 2×ATR poniżej kursu, <b>cel</b> = 3×ATR powyżej. ⚠ = publikacja wyników
w horyzoncie (kurs może mocno skoczyć w obie strony). <b>Newsy</b>: od −1 (bardzo złe) do +1 (bardzo dobre).</p></details>
{''.join(sections)}
<h2>Tło makro (wydźwięk {ctx['macro_sent']:+.2f})</h2>{('<p><b>CNN Fear &amp; Greed (akcje USA):</b> ' + str(ctx['sfg'][0]) + ' (' + e(str(ctx['sfg'][1])) + ') – 0 = skrajny strach, 100 = skrajna chciwość.</p>') if ctx['sfg'][0] is not None else ''}{('<p><b>' + e(ctx['sums']['macro']) + '</b></p>') if ctx['sums']['macro'] else ''}<ul>{links(ctx['macro'])}</ul>
{metals_news}
{crypto_news}
<p><small>To nie jest rekomendacja inwestycyjna. Wyniki historyczne nie gwarantują przyszłych.
Kryptowaluty i CFD są wysoce ryzykowne.</small></p></body></html>"""
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(doc)

if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Skaner XTB: akcje, ETF-y, surowce, indeksy, waluty, krypto – szansa zysku po kosztach")
    ap.add_argument("--watchlist", default=os.path.join(HERE, "watchlist.txt"))
    ap.add_argument("--horizon", type=int, default=20, help="horyzont w sesjach giełdowych (20 ≈ miesiąc)")
    ap.add_argument("--years", type=int, default=15, help="ile lat historii do nauki")
    ap.add_argument("--out", default=os.path.join(HERE, "raporty"))
    ap.add_argument("--no-news", action="store_true", help="bez newsów (szybciej)")
    ap.add_argument("--no-names", action="store_true", help="nie pobieraj nazw spółek")
    ap.add_argument("--waga-newsow", type=float, default=0.01,
                    help="ile newsy mogą przesunąć wynik: 0.01 = ±1 pp; mało, bo skuteczność newsów nie jest jeszcze sprawdzona")
    ap.add_argument("--waga-fundamentow", type=float, default=0.01,
                    help="ile dane fundamentalne i analitycy mogą przesunąć wynik akcji: 0.01 = ±1 pp")
    ap.add_argument("--no-fund", action="store_true", help="bez danych fundamentalnych (szybciej)")
    ap.add_argument("--waluta-konta", default="PLN", help="waluta Twojego konta w XTB: PLN, EUR, USD… (zwroty liczone w niej)")
    ap.add_argument("--koszty", type=float, default=1.0, help="mnożnik kosztów XTB (1 = typowe, 0 = bez kosztów)")
    ap.add_argument("--bez-auto-wag", action="store_true", help="nie wyliczaj wag newsów z historii, użyj ręcznych")
    ap.add_argument("--waga-spolecznosci", type=float, default=0.0,
                    help="ile nastroje inwestorów (StockTwits, Reddit, pozycjonowanie krypto) mogą przesunąć wynik: 0 = tylko informacja w raporcie")
    ap.add_argument("--no-social", action="store_true", help="bez sygnałów nieoficjalnych (szybciej)")
    ap.add_argument("--ntfy", default=os.environ.get("NTFY_TOPIC", ""),
                    help="nazwa kanału w aplikacji ntfy – wtedy najlepsze okazje przychodzą jako powiadomienie na telefon")
    ap.add_argument("--url-raportu", default=os.environ.get("URL_RAPORTU", ""), help="link otwierany po kliknięciu powiadomienia")
    ap.add_argument("--zachowaj", type=int, default=60, help="ile ostatnich raportów trzymać w archiwum")
    ap.add_argument("--no-open", action="store_true", help="nie otwieraj raportu w przeglądarce")
    _a = ap.parse_args()
    if "pelny" in (_a.out or ""):
        INNY_LINK = "<a href='../'>⚡ Szybki raport (ulubione)</a>"
    run(_a)
