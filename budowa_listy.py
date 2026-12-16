"""Buduje szeroką listę instrumentów (ok. 2500–3000) w formacie symboli XTB.

Bierze największe spółki z giełd dostępnych w XTB (screener Yahoo, sortowanie po kapitalizacji),
dokłada stałą listę ETF-ów oraz surowce/indeksy/waluty/krypto z watchlist.txt.
Gdy screener nie odpowie, zostawia poprzednią wersję pliku (nic nie psuje).
"""
import sys, time
import yfinance as yf
from yfinance import EquityQuery

OUT = "watchlist_xtb_pelna.txt"

# region Yahoo: (giełdy, ile największych spółek, przyrostek Yahoo -> przyrostek XTB)
RYNKI = [
    ("USA",            ["NMS", "NYQ", "NGM", "NCM", "ASE"], 1100, None, "US"),
    ("Polska",         ["WSE"], 250, ".WA", "PL"),
    ("Niemcy",         ["GER"], 160, ".DE", "DE"),
    ("Wielka Brytania",["LSE"], 150, ".L",  "UK"),
    ("Francja",        ["PAR"], 110, ".PA", "FR"),
    ("Szwajcaria",     ["EBS"],  60, ".SW", "CH"),
    ("Włochy",         ["MIL"],  60, ".MI", "IT"),
    ("Holandia",       ["AMS"],  50, ".AS", "NL"),
    ("Hiszpania",      ["MCE"],  50, ".MC", "ES"),
    ("Szwecja",        ["STO"],  60, ".ST", "SE"),
    ("Dania",          ["CPH"],  30, ".CO", "DK"),
    ("Norwegia",       ["OSL"],  30, ".OL", "NO"),
    ("Finlandia",      ["HEL"],  25, ".HE", "FI"),
    ("Belgia",         ["BRU"],  25, ".BR", "BE"),
    ("Portugalia",     ["LIS"],  10, ".LS", "PT"),
]

ETF = ("SPY QQQ VOO VTI IWM DIA RSP EEM EFA VEA VWO VXUS ARKK SMH SOXX XLE XLF XLK XLV XLI XLY XLP XLU XLB "
       "XLRE XLC TLT IEF SHY LQD HYG AGG BND GLD IAU SLV GDX GDXJ URA USO UNG IBIT ETHA KWEB FXI INDA EWZ EWJ "
       "EWG EWU EWY EWT VNQ SCHD VIG JEPI QUAL MTUM USMV IJR IJH MDY VUG VTV IWF IWD XBI IBB KRE ITA ICLN TAN "
       "LIT BOTZ HACK CIBR COPX REMX SIL PPLT PALL DBA CORN WEAT").split()
ETF_DE = ("EUNL VWCE SXR8 IS3N EXS1 XDWD SPPW IUSQ EQQQ SXRV EUNA VUSA VWRL IWDA 4GLD XAD5 ZPRV ZPRX "
          "IS3S QDVE EXSA DBXD XDAX").split()


def pobierz(gieldy, ile):
    q = EquityQuery("is-in", ["exchange", *gieldy])
    wynik, offset = [], 0
    while offset < ile:
        for proba in range(3):
            try:
                r = yf.screen(q, offset=offset, size=min(250, ile - offset),
                              sortField="intradaymarketcap", sortAsc=False)
                break
            except Exception as e:
                print("  błąd screenera:", e, file=sys.stderr)
                time.sleep(5)
        else:
            break
        quotes = (r or {}).get("quotes", [])
        if not quotes:
            break
        wynik += [x.get("symbol") for x in quotes if x.get("quoteType", "EQUITY") == "EQUITY" and x.get("symbol")]
        offset += len(quotes)
        time.sleep(1)
    return wynik


def main():
    try:
        stare = [l.strip() for l in open(OUT, encoding="utf-8") if l.strip() and not l.startswith("#")]
    except FileNotFoundError:
        stare = []
    inne = [l.strip() for l in open("watchlist.txt", encoding="utf-8")
            if l.strip() and not l.startswith("#") and "." not in l.strip()]

    linie, widziane, akcje = ["# Pełna lista XTB – generowana automatycznie przez budowa_listy.py"], set(), 0

    def dodaj(sym):
        if sym and sym not in widziane:
            widziane.add(sym)
            linie.append(sym)
            return True
        return False

    for nazwa, gieldy, ile, suf_y, suf_x in RYNKI:
        syms = pobierz(gieldy, ile)
        print(f"{nazwa}: {len(syms)}")
        linie.append(f"# {nazwa}")
        for s in syms:
            if suf_y is None:
                if "." in s and not s.replace(".", "").isalnum():
                    continue
                if "^" in s or "=" in s:
                    continue
                x = s.replace("-", ".") + ".US"
            else:
                if not s.endswith(suf_y):
                    continue
                x = s[: -len(suf_y)].replace("-", ".") + "." + suf_x
            akcje += dodaj(x)

    if akcje < 500:  # screener nie zadziałał – zostaw starą listę
        print(f"Za mało spółek ze screenera ({akcje}) – zostawiam poprzednią listę.")
        return

    linie.append("# Ważne spółki z poprzedniej listy (np. świeże debiuty)")
    for s in stare:
        if s.endswith((".US", ".DE", ".PL", ".FR", ".NL", ".UK")) and s.split(".")[0] not in ETF + ETF_DE:
            dodaj(s)
    linie.append("# ETF-y")
    for e in ETF:
        dodaj(e + ".US")
    for e in ETF_DE:
        dodaj(e + ".DE")
    linie.append("# Surowce, indeksy, waluty, krypto")
    for s in inne:
        dodaj(s)

    open(OUT, "w", encoding="utf-8").write("\n".join(linie) + "\n")
    print(f"Zapisano {len(widziane)} instrumentów do {OUT}")


if __name__ == "__main__":
    main()
