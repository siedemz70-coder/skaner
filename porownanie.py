"""Stary i nowy skaner na tych samych danych: co roku uczą się tylko z przeszłości i prognozują kolejny rok."""
import sys, re, warnings, numpy as np, pandas as pd
warnings.filterwarnings("ignore")
import skaner as N, skaner_stary as O
src = open("eksperyment.py", encoding="utf-8").read().split("def nowe(")[0]
exec(src.replace("allsy = W + INNE", "allsy = A + INNE"))
def wiele(M, model, st, X):
    if model is None: return np.full(len(X), st["base"])
    raw = model.predict(X); rows = st["calib"]
    c = np.interp(raw, [r["raw"] for r in rows], [r["cal"] for r in rows])
    return st["base"] + (c - (st["srodek"] if M is N else st["base"])) * st["shrink"]
grupy = [("akcje", A)] + [(g, [s for s in INNE if S.group_of(mp[s][1]) == g]) for g in ("surowce", "indeksy", "waluty", "krypto")]
allr = []
for g, sy in grupy:
    F = {}; h = S.horizon_for(g, H)
    for s in sy:
        y, m = mp[s]
        if y not in data: continue
        df = data[y]; b = next((data[t].Close for t in S.BENCH.get(m, ["SPY"]) if t in data), data["SPY"].Close)
        cur = S.inst_currency(s, m); fx = S.fx_series(data, cur, ACCT)
        conv = df.Close if fx is None else df.Close * fx.reindex(df.index).ffill()
        f = S.features(df, b, mac); r = (conv.shift(-h) / conv - 1).clip(-.9, 3) - S.cost_pct(g, cur not in (None, ACCT) and g == "akcje", H) / 100
        f["r"] = r; f["y"] = np.where(r.isna(), np.nan, (r > 0) * 1.); F[s] = f
    S.add_cross_sectional(F, list(F)); fe = [c for c in next(iter(F.values())).columns if c not in ("y", "r")]
    for yr in range(2020, 2027):
        t0, t1 = pd.Timestamp(yr, 1, 1), pd.Timestamp(yr + 1, 1, 1); cut = t0 - pd.Timedelta(days=int(H * 1.6) + 5)
        te = pd.concat({s: f[(f.index >= t0) & (f.index < t1)] for s, f in F.items()}, names=["sym", "date"]).dropna(subset=fe + ["y"])
        if len(te) < 50: continue
        o = te[["y", "r"]].reset_index(); o["g"] = g; o["rok"] = yr
        for nm, M, lata in (("stary", O, 8), ("nowy8", N, 8), ("nowy15", N, 15)):
            fr = [f[(f.index < cut) & (f.index >= t0 - pd.DateOffset(years=lata))] for f in F.values()]
            model, st = M.train_group(fr, fe, h, f"{g} {yr} {nm}"); o[nm] = wiele(M, model, st, te[fe].values)
            if nm != "stary": o["baza" + nm[4:]] = st["base"]
        allr.append(o)
R = pd.concat(allr)
for g, x in R.groupby("g"):
    for nm in ("stary", "nowy8", "nowy15", "baza8", "baza15"):
        roc = x.groupby("rok").apply(lambda z: ((z[nm] - z.y) ** 2).mean() - ((z.stary - z.y) ** 2).mean())
        gora = x.groupby("date")[nm].rank(pct=True) > .8
        # błąd kalibracji: obiecane minus faktyczne, w koszykach
        q = pd.cut(x[nm], np.arange(0, 1.01, .05)); ece = sum(len(z) * abs(z[nm].mean() - z.y.mean()) for _, z in x.groupby(q, observed=True)) / len(x)
        print(f"POR H={H} {g:8s} {nm:7s} brier={((x[nm]-x.y)**2).mean():.4f} ece={ece:.3f} obiecane={x[nm].mean():.3f} faktyczne={x.y.mean():.3f} top={x.y[gora].mean():.3f} rozrzut={x[nm].std():.3f} lepszy_lat={(roc<0).sum()}/{len(roc)}", flush=True)
print("KONIEC")
