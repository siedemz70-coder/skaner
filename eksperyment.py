"""Uczciwy test wariantów skanera: kolejne lata jako dane niewidziane; wybór wariantu na latach <=2023, sprawdzenie na 2024+."""
import sys, time, math, json, warnings
import numpy as np, pandas as pd
import skaner as S
warnings.filterwarnings("ignore")
H = int(sys.argv[1]); FAKE = "--fake" in sys.argv
ACCT = "PLN"; YEARS = 15

def lista(plik):
    out = []
    for l in open(plik, encoding="utf-8-sig"):
        s = l.split("#")[0].strip()
        if s and s not in out: out.append(s)
    return out
wl = lista("watchlist.txt")
A = [s for s in wl if S.group_of(S.xtb_to_yahoo(s)[1]) == "akcje"]
limits = {"US": 300, "PL": 50, "DE": 40, "UK": 40, "FR": 35, "NL": 15, "ES": 15, "IT": 15, "CH": 20, "SE": 20, "DK": 10, "NO": 10, "FI": 8, "BE": 8}
cnt, W = {}, list(A)
for s in lista("watchlist_xtb_pelna.txt"):
    y, m = S.xtb_to_yahoo(s)
    if S.group_of(m) != "akcje" or s in W or "." not in s: continue
    if cnt.get(m, 0) < limits.get(m, 0): cnt[m] = cnt.get(m, 0) + 1; W.append(s)
INNE = [s for s in wl if s not in A]

def pobierz(ts):
    if FAKE:
        idx = pd.bdate_range("2012-01-01", "2026-12-30"); out = {}
        for i, t in enumerate(ts):
            g = np.random.default_rng(i); c = 100 * np.exp(np.cumsum(g.normal(.0003, .015, len(idx))))
            out[t] = pd.DataFrame(dict(Open=c, High=c * 1.01, Low=c * .99, Close=c, Volume=1e6 * g.lognormal(size=len(idx))), index=idx)
        return out
    import yfinance as yf
    out = {}
    for i in range(0, len(ts), 40):
        ch = ts[i:i + 40]
        for proba in range(3):
            miss = [t for t in ch if t not in out]
            if not miss: break
            d = yf.download(miss, period=f"{YEARS}y", interval="1d", auto_adjust=True, progress=False, threads=4, group_by="ticker")
            for t in miss:
                try: x = d[t][["Open", "High", "Low", "Close", "Volume"]].dropna(subset=["Close"])
                except Exception: continue
                if len(x) > 600:
                    x.index = pd.to_datetime(x.index).tz_localize(None).normalize(); out[t] = x[~x.index.duplicated(keep="last")]
            time.sleep(2 + 8 * proba)
    return out

allsy = W + INNE
mp = {s: S.xtb_to_yahoo(s) for s in allsy}
bench_t = [t for m in {m for _, m in mp.values()} for t in S.BENCH.get(m, ["SPY"])]
curs = {S.inst_currency(s, m) for s, (_, m) in mp.items()} - {None, ACCT}
extra = ["^VIX", "^TNX", "^IRX", "DX-Y.NYB", "HYG", "IEF", "SPY"] + [f"{c}{ACCT}=X" for c in curs]
data = pobierz(list(dict.fromkeys([y for y, _ in mp.values()] + bench_t + extra)))
print("pobrano", len(data), "z", len(allsy), flush=True)
mac = S.macro_frame(data)
mac2 = mac.copy()
if "HYG" in data and "IEF" in data:
    cr = data["HYG"].Close / data["IEF"].Close; mac2["credit60"] = cr / cr.shift(60) - 1
if "^TNX" in data and "^IRX" in data: mac2["curve"] = (data["^TNX"].Close - data["^IRX"].Close) / 5
spy = data["SPY"].Close
for n in (20, 60, 250): mac2[f"spy_mom{n}"] = spy / spy.shift(n) - 1
mac2["spy_vol20"] = spy.pct_change().rolling(20).std() * 16
mac2["vix_prem"] = mac2.get("vix_lvl", 0) - np.log(mac2["spy_vol20"] / .2)

def nowe(f, df, b):
    c = df.Close; r = c.pct_change(); rb = b.reindex(df.index).ffill().pct_change()
    f["n_mom12_1"] = (c.shift(20) / c.shift(250) - 1).clip(-5, 5)
    f["n_vol60"] = r.rolling(60).std() * 16; f["n_vol250"] = r.rolling(250).std() * 16
    f["n_beta"] = (r.rolling(250).cov(rb) / rb.rolling(250).var()).clip(-3, 5)
    f["n_max20"] = r.rolling(20).max(); f["n_ret1"] = r.clip(-.5, .5)
    f["n_resmom"] = f["n_mom12_1"] - f["n_beta"] * (b.shift(20) / b.shift(250) - 1).reindex(df.index).ffill()
    f["n_skew"] = r.rolling(120).skew()
    f["n_trend"] = (r > 0).rolling(120).mean() - .5
    return f

RK = ["n_mom12_1", "n_vol60", "n_vol250", "n_beta", "n_max20", "n_resmom", "ret_5", "mom_20", "from_high", "dist_sma200", "rsi", "vol_trend"]
def zbuduj(syms, g):
    F = {}; h = S.horizon_for(g, H)
    for s in syms:
        y, m = mp[s]
        if y not in data: continue
        df = data[y]; b = next((data[t].Close for t in S.BENCH.get(m, ["SPY"]) if t in data), spy)
        cur = S.inst_currency(s, m); fx = S.fx_series(data, cur, ACCT)
        conv = df.Close if fx is None else df.Close * fx.reindex(df.index).ffill()
        f = S.features(df, b, mac2)
        f = nowe(f, df, b)
        f["n_fx60"] = 0.0 if fx is None else (fx / fx.shift(60) - 1).reindex(df.index).ffill()
        cost = S.cost_pct(g, cur not in (None, ACCT) and g == "akcje", H) / 100
        r = (conv.shift(-h) / conv - 1).clip(-.9, 3) - cost
        f["r"] = r; f["y"] = np.where(r.isna(), np.nan, (r > 0) * 1.)
        F[s] = f
    if len(F) >= 3: S.add_cross_sectional(F, list(F))
    big = pd.concat(F, names=["sym", "date"]).reset_index()
    by = big.groupby("date")
    for c in RK: big["nr_" + c] = by[c].rank(pct=True) - .5
    big["n_breadth20"] = by["mom_20"].transform(lambda x: (x > 0).mean()) - .5
    big["med"] = by["r"].transform("median"); big["yrel"] = np.where(big.r.isna(), np.nan, (big.r > big.med) * 1.)
    d = np.sort(big.date.unique()); keep = set(d[::5]); big = big[big.date.isin(keep)]
    return big.replace([np.inf, -np.inf], np.nan)

def fit(kind, X, y):
    from sklearn.ensemble import HistGradientBoostingClassifier as HG
    from sklearn.linear_model import LogisticRegression
    if kind == "logit":
        mu, sd = X.mean(0), X.std(0) + 1e-9
        m = LogisticRegression(C=0.01, max_iter=300).fit(np.clip((X - mu) / sd, -4, 4), y)
        return lambda Z: m.predict_proba(np.clip((Z - mu) / sd, -4, 4))[:, 1]
    if kind == "gbm":
        ms = [HG(max_depth=4, learning_rate=.03, max_iter=200, min_samples_leaf=max(100, len(y) // 100), l2_regularization=20, max_features=.4, random_state=i).fit(X, y) for i in range(3)]
        return lambda Z: np.mean([m.predict_proba(Z)[:, 1] for m in ms], 0)
    a, b = fit("logit", X, y), fit("gbm", X, y)
    return lambda Z: (a(Z) + b(Z)) / 2

def lg(p): p = np.clip(p, .01, .99); return np.log(p / (1 - p))
def ocen(o, mask):
    o = o[mask]
    if len(o) < 200: return None
    day = [S.auc(x.y.values, x.p.values) for _, x in o.groupby("date") if len(x) >= 10]
    day = [d for d in day if d == d]
    rk = o.groupby("date").p.rank(pct=True)
    top = o[rk > .8]; bot = o[rk <= .2]
    dd = (top.groupby("date").y.mean() - o.groupby("date").y.mean()).dropna()
    # błąd z bloków długości horyzontu (nakładające się okna)
    k = max(1, H // 5); bl = dd.groupby(np.arange(len(dd)) // k).mean(); se = bl.std() / math.sqrt(max(len(bl), 1))
    q = o.c >= .6
    return dict(auc=S.auc(o.y.values, o.p.values), auc_dz=np.mean(day) if day else np.nan, base=o.y.mean(), top=top.y.mean(), bot=bot.y.mean(), zysk=dd.mean(), se=se,
                rtop=top.r.mean(), rall=o.r.mean(), bss=1 - ((o.c - o.y) ** 2).mean() / ((o.b - o.y) ** 2).mean(), n60=q.mean(), hit60=o.y[q].mean() if q.any() else np.nan)

def test(big, tr_syms, te_syms, feats, kind, label):
    d = big.dropna(subset=feats + ["y"]); outs = []; prev = []
    emb = pd.Timedelta(days=int(H * 1.6) + 5)
    for yr in range(2017, 2027):
        t0, t1 = pd.Timestamp(yr, 1, 1), pd.Timestamp(yr + 1, 1, 1)
        tr = d[(d.date < t0 - emb) & d.sym.isin(tr_syms)]; te = d[(d.date >= t0) & (d.date < t1) & d.sym.isin(te_syms)]
        if len(tr) < 1500 or len(te) < 50: continue
        f = fit(kind, tr[feats].values.astype("float32"), tr[label].values)
        o = te[["date", "sym", "y", "r"]].copy(); o["p"] = f(te[feats].values.astype("float32"))
        o["b"] = tr[tr.sym.isin(te_syms)].y.mean()
        if prev:   # kalibracja tylko na wcześniejszych, już rozliczonych latach
            from sklearn.linear_model import LogisticRegression
            z = pd.concat(prev); z = z[z.date < t0 - emb]
            m = LogisticRegression(C=1).fit(lg(z.p.values)[:, None], z.y); o["c"] = m.predict_proba(lg(o.p.values)[:, None])[:, 1]
        else: o["c"] = np.nan
        prev.append(o); outs.append(o)
    return pd.concat(outs).dropna(subset=["c"]) if outs else None

def druk(nazwa, o):
    if o is None: return print(nazwa, "brak"), None
    for lab, m in (("dev", o.date < "2024"), ("HOLD", o.date >= "2024")):
        s = ocen(o, m)
        if s: print(f"WYN H={H} {nazwa:38s} {lab:4s} " + " ".join(f"{k}={v:.3f}" for k, v in s.items()), flush=True)

big = zbuduj(W, "akcje"); WS = [s for s in W if s in set(big.sym)]
AS = [s for s in A if s in set(big.sym)]
print("wierszy", len(big), "spółek", len(WS), "z listy", len(AS), flush=True)
nonf = {"sym", "date", "y", "r", "med", "yrel"}
new = [c for c in big.columns if c not in nonf]
extra_m = {"credit60", "curve", "spy_mom20", "spy_mom60", "spy_mom250", "spy_vol20", "vix_prem"}
old = [c for c in new if not c.startswith(("n_", "nr_")) and c not in extra_m]
rel = [c for c in new if c not in extra_m and c not in mac.columns and c not in ("month_sin", "month_cos", "breadth", "n_breadth20", "regime")]
for nm, tr, fs, lab in (("stare/mala", AS, old, "y"), ("stare/szeroka", WS, old, "y"), ("nowe/szeroka", WS, new, "y"), ("wzgledne/szeroka", WS, rel, "yrel")):
    for kind in ("logit", "gbm", "ens"):
        o = test(big, tr, WS, fs, kind, lab)
        if o is not None:
            druk(f"{nm}/{kind}/ocena:lista", o[o.sym.isin(AS)]); druk(f"{nm}/{kind}/ocena:szeroka", o)
del big
for g in ("surowce", "indeksy", "waluty", "krypto"):
    sy = [s for s in INNE if S.group_of(mp[s][1]) == g and mp[s][0] in data]
    if not sy: continue
    b = zbuduj(sy, g); fs_new = [c for c in b.columns if c not in nonf]; fs_old = [c for c in fs_new if c in old]
    for nm, fs in (("stare", fs_old), ("nowe", fs_new)):
        fs = [c for c in fs if b[c].notna().mean() > .5]
        for kind in ("logit", "ens"): druk(f"{g}/{nm}/{kind}", test(b, sy, sy, fs, kind, "y"))
print("KONIEC")
