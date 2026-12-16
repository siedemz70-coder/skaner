"""Sprawdzian: czy gotowy model Chronos-Bolt (Amazon, uczony na ogromnej liczbie szeregów czasowych)
przewiduje 20-sesyjny wzrost lepiej niż obecny model skanera. Wynik -> docs/test_chronos.json.
Liczy na próbce instrumentów i dat z przeszłości (bez podglądania przyszłości)."""
import json, random, math, datetime as dt
import numpy as np, pandas as pd, torch, yfinance as yf
from chronos import BaseChronosPipeline
import skaner

H, KOSZT, CTX = 20, 0.005, 512
Q = [0.05, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 0.95]
lista = [l.strip() for l in open("watchlist_xtb_pelna.txt", encoding="utf-8") if l.strip() and not l.startswith("#")]
random.seed(7)
probka = random.sample(lista, min(150, len(lista)))
pipe = BaseChronosPipeline.from_pretrained("amazon/chronos-bolt-small", device_map="cpu", torch_dtype=torch.float32)

def p_wzrostu(q, last):
    """Z kwantyli prognozy na koniec horyzontu: szansa, że cena > cena dziś * (1+koszt)."""
    prog = last * (1 + KOSZT)
    if prog <= q[0]: return 0.97
    if prog >= q[-1]: return 0.03
    return 1 - float(np.interp(prog, q, Q))

ctxs, meta = [], []
for sym in probka:
    y, _ = skaner.xtb_to_yahoo(sym)
    df = skaner._one(yf, y, 6)
    if df is None or len(df) < CTX + 300:
        continue
    c = df.Close.values.astype("float32")
    for i in range(len(c) - 2 * 252, len(c) - H, 25):      # ostatnie ~2 lata, co 25 sesji
        ctxs.append(torch.tensor(c[i - CTX:i])); meta.append((sym, c[i - 1], c[i - 1 + H]))
print("próbek:", len(ctxs))
ps = []
for k in range(0, len(ctxs), 64):
    qs, _ = pipe.predict_quantiles(ctxs[k:k + 64], prediction_length=H, quantile_levels=Q)
    for j, row in enumerate(qs[:, -1, :].numpy()):
        ps.append(p_wzrostu(np.sort(row), float(meta[k + j][1])))
y = np.array([float(m[2] > m[1] * (1 + KOSZT)) for m in meta]); p = np.array(ps)
a = skaner.auc(y, p)
hi = p >= np.quantile(p, 0.8)
wynik = dict(data=dt.date.today().isoformat(), model="chronos-bolt-small", probek=len(y), auc=round(float(a), 4),
             trafien_top20=round(float(y[hi].mean()), 4), bazowo=round(float(y.mean()), 4),
             srednia_p=round(float(p.mean()), 4), obiecane_top20=round(float(p[hi].mean()), 4))
print(wynik)
json.dump(wynik, open("docs/test_chronos.json", "w"), ensure_ascii=False, indent=1)
