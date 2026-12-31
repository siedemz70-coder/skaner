# Skaner XTB – instrukcja

Co skanuje: akcje i ETF-y, metale i surowce (złoto, srebro, platyna, pallad, miedź, ropa, gaz, zboża,
kawa, kakao), indeksy (US500, US100, DE40, W20…), waluty (EURUSD, EURPLN, USDPLN, CHFPLN…) i kryptowaluty.
Co bierze pod uwagę:
- **Analiza techniczna:** trend (SMA50/200, ADX), momentum (1–12 mies.), RSI, MACD, stochastyk, Bollinger,
  wolumen i OBV, wybicia, odległość od szczytu i dołka, zmienność, siła względna, sezonowość.
- **Tło makro w modelu (z 8-letnią historią):** VIX (strach na rynku), rentowność 10-letnich obligacji USA, siła dolara.
- **Uczenie maszynowe:** regresja logistyczna, gradient boosting i ich połączenie. Dla każdej grupy skaner
  wybiera ten model, który najlepiej sprawdził się na danych, których nie widział.
- **Fundamenty spółek:** C/Z, wzrost przychodów i zysku, marża, zadłużenie, cena docelowa i rekomendacje analityków,
  krótka sprzedaż, dywidenda.
- **Kalendarz wyników:** ostrzeżenie ⚠, gdy spółka publikuje wyniki w horyzoncie analizy.
- **Newsy** dla każdego instrumentu plus tło (gospodarka, krypto, surowce) i indeks Fear & Greed dla krypto.
  Z kluczem API ocenia je AI razem z danymi technicznymi i fundamentalnymi.
- **Ranking na tle innych:** momentum i siła względna liczone też jako miejsce w rankingu w grupie oraz
  szerokość rynku (ile instrumentów jest w trendzie wzrostowym).
- **Twoja waluta i koszty XTB:** skaner liczy szansę, że zarobisz **w walucie swojego konta, po kosztach**
  (spread, przewalutowanie 0,5% w każdą stronę dla akcji w obcej walucie, punkty swapowe CFD).
  Akcja może urosnąć w dolarach, a i tak dać stratę w złotówkach.
- **Kalibracja:** test kroczący na 4 okresach. Prawdopodobieństwa są poprawiane tak, żeby „60%” znaczyło,
  że w historii zarabiało ok. 60% takich sygnałów. Tabela kalibracji jest w raporcie.
- **Przedział niepewności** przy każdym wyniku (np. 58%, przedział 54–62%).
- **Ostrzeżenia:** publikacja wyników w horyzoncie, niska płynność, brak świeżych notowań oraz bardzo podobne
  pozycje w czołówce (kupując obie, podwajasz to samo ryzyko).
- **Sygnały nieoficjalne:**
  - insiderzy (zarząd, główni akcjonariusze): czy w ostatnich 6 mies. kupowali, czy sprzedawali akcje własnej spółki;
  - świeże podwyżki i obniżki rekomendacji analityków (60 dni);
  - rynek opcji (spółki z USA): stosunek put/call i oczekiwana zmienność;
  - nastroje inwestorów indywidualnych: StockTwits (spółki z USA) i Reddit;
  - krypto: funding rate i stosunek pozycji long/short na Binance (przegrzane longi to często sygnał ostrzegawczy);
  - CNN Fear & Greed dla akcji z USA.
  Trafiają do oceny AI, a bez AI do wyniku z wagą 0 (tylko informacja; opcja `--waga-spolecznosci`).
- **Samouczenie wagi newsów:** po 120 różnych dniach rozliczonych prognoz (ok. pół roku)
  skaner sam wylicza, ile naprawdę warte są newsy, fundamenty i tło, i używa tych wag zamiast domyślnych.
- **Wynik:** szansa zysku, przedział niepewności, oczekiwany zwrot po kosztach, stop-loss i cel cenowy.

XTB wyłączyło swoje API 14.03.2025, więc notowania pochodzą z Yahoo Finance, a newsy z Google News
(zbiera m.in. Reuters, Bloomberg, CNBC, Bankier, Money.pl). Transakcje składasz sam w xStation.

## Instalacja na Windows (jednorazowo)
1. Zainstaluj Pythona 3.10 lub nowszego z https://www.python.org/downloads/
   WAŻNE: na pierwszym ekranie instalatora zaznacz „Add python.exe to PATH”.
2. Rozpakuj ten folder, np. do Dokumentów.
3. Otwórz **URUCHOM.bat** w Notatniku i w linii `set WALUTA=PLN` wpisz walutę swojego konta w XTB
   (PLN, EUR, USD…). Zapisz.
4. Kliknij dwukrotnie **URUCHOM.bat**. Za pierwszym razem sam doinstaluje biblioteki (1–2 min).

Pierwsze uruchomienie trwa ok. 10–15 minut (15 lat historii dla każdego instrumentu plus newsy).
Na koniec raport otworzy się sam w przeglądarce. Kopie zostają w folderze `raporty`.

## Analiza newsów przez AI (zalecane)
Bez tego skaner ocenia newsy prostym słownikiem słów („rekord”, „spadek”…), co jest mało dokładne.
Z kluczem API każdy zestaw nagłówków czyta model AI (Claude). Odróżnia ważne fakty (wyniki, prognozy,
kary, regulacje, decyzje banków centralnych) od szumu, ocenia wpływ na cenę i pisze w raporcie
1–2 zdania po polsku, co się dzieje.

1. Załóż konto na https://console.anthropic.com, doładuj kilka dolarów i utwórz klucz API (zaczyna się od `sk-ant-`).
2. Utwórz w folderze skanera plik **klucz_api.txt** i wklej do niego sam klucz.
3. Uruchom skaner jak zwykle. W oknie pojawi się „analiza AI”.

Koszt: jedno uruchomienie to ok. 80 krótkich zapytań do najtańszego modelu, zwykle kilka–kilkanaście
centów (aktualny cennik jest na stronie Anthropic). Klucza nie pokazuj nikomu.

## Twoja lista: watchlist.txt
Wpisuj symbole tak jak w xStation, jeden w linii:
- akcje i ETF-y: AAPL.US, CDR.PL, SAP.DE, VOD.UK, EUNL.DE, GLD.US…
- metale i surowce: GOLD, SILVER, PLATINUM, PALLADIUM, COPPER, OIL, OIL.WTI, NATGAS, GASOLINE,
  ALUMINIUM, WHEAT, CORN, SOYBEAN, COFFEE, COCOA, SUGAR
- indeksy: US500, US100, US30, US2000, DE40, UK100, FRA40, EU50, JP225, HK.CASH, W20, VIX
- waluty: EURUSD, GBPUSD, USDJPY, USDCHF, EURPLN, USDPLN, CHFPLN, GBPPLN, EURCHF, AUDUSD
- krypto: BITCOIN, ETHEREUM, SOLANA, RIPPLE, CARDANO, DOGECOIN, LITECOIN, CHAINLINK, POLKADOT,
  AVALANCHE, BINANCECOIN, STELLAR, TRON, UNISWAP, POLYGON… (albo bezpośrednio BTC-USD)
Linie zaczynające się od # są pomijane.

## Opcje
Możesz je dopisać w wierszu poleceń, np. `python skaner.py --horizon 5 --waga-newsow 0.1`
- `--waluta-konta PLN` – waluta konta (w URUCHOM.bat ustawiasz ją w linii `set WALUTA=`).
- `--koszty 1` – mnożnik kosztów XTB (0 = pomiń koszty, 2 = licz podwójne, np. przy małych kwotach).
- `--no-social` – bez sygnałów nieoficjalnych (szybciej).
- `--bez-auto-wag` – nie wyliczaj wag newsów z historii, tylko użyj ręcznych.
- `--horizon 20` – horyzont w sesjach (5 = tydzień, 20 = miesiąc, 60 = kwartał). Dla krypto skaner sam przelicza go na dni.
- `--waga-newsow 0.01` (domyślnie ±1 pp) – jak mocno newsy przesuwają wynik: 0.05 = do ±5 pp (+2 pp tło), 0.10 = do ±10 pp.
  Domyślnie jest ostrożnie, bo wpływu newsów nie da się jeszcze zmierzyć na historii (patrz niżej).
- `--waga-fundamentow 0.01` (domyślnie ±1 pp) – ile fundamenty i analitycy mogą przesunąć wynik akcji (0.03 = ±3 pp).
- `--no-fund` – bez danych fundamentalnych (szybciej).
- `--years 8` – ile lat historii do nauki modelu.
- `--no-news` – bez newsów (szybciej).
- `--no-open` – nie otwieraj raportu automatycznie.

## Automat codziennie
Harmonogram zadań Windows → „Utwórz zadanie podstawowe” → Codziennie, np. 22:30 →
„Uruchom program” → wskaż plik URUCHOM.bat. Jeśli okno ma się zamykać samo, usuń z URUCHOM.bat linię `pause`.

## Jak czytać raport
- **P(wzrost)** – szacowana szansa, że cena na końcu horyzontu będzie wyżej niż teraz.
  ~50–55% to wynik neutralny, powyżej ~58% to wyraźniejszy sygnał.
- **Zaufanie do modelu** – skaner sprawdza się na najnowszych 20% historii, której nie widział.
  Jeśli nie bije losowości, wyniki są ściągane do poziomu bazowego, żeby nie pokazywać fałszywej pewności.
- **Newsy** – od −1 (bardzo złe) do +1 (bardzo dobre), a obok (z AI) krótkie wyjaśnienie.
- **Oczek. zwrot** – typowa (mediana) zmiana ceny w horyzoncie dla podobnych sygnałów w teście.
- **Stop / cel** – stop-loss 2×ATR poniżej kursu i cel 3×ATR powyżej (ATR = typowy dzienny ruch).
- **⚠ wyniki za X dni** – spółka publikuje wyniki w horyzoncie; kurs może wtedy mocno skoczyć w obie strony.
- **Wybrany model i średni zwrot najlepszych sygnałów** są w szarej ramce nad każdą tabelą. To uczciwy test,
  ile skaner naprawdę wnosi.

## Historia newsów: raporty/historia_newsow.csv
Każde uruchomienie dopisuje ocenę newsów i kurs każdego instrumentu. Po 2–3 miesiącach codziennego
używania z tych danych da się policzyć, ile newsy naprawdę przewidują, i ustawić `--waga-newsow` na podstawie
faktów, a nie zgadywania.

## Czego skaner nie wie (żebyś znała ograniczenia)
- **Efekt przetrwania:** uczy się na spółkach, które dziś są na Twojej liście, czyli takich, które przetrwały.
  Upadłych w danych nie ma, więc historia wygląda trochę lepiej niż w rzeczywistości.
- **Fundamenty to stan na dziś**, bez historii, więc ich wagi nie da się sprawdzić wstecz – stąd mała waga
  i samouczenie z Twojej historii.
- **Koszty są przybliżone.** Dokładne swapy i spready sprawdzisz w xStation (tabela specyfikacji instrumentów).
- **Nie ma (bo nie ma darmowego, rzetelnego źródła):** wpisów z X/Twittera (płatne API), Google Trends
  (blokuje automaty), transakcji polityków USA, danych z dark pooli i portfeli „wielorybów” krypto.
  Nastroje z Reddita i StockTwits to szum z ziarnem prawdy – dlatego mała waga, a prawdziwą sprawdzi samouczenie.
- Zdarzeń nagłych (wojna, upadek banku, nagła decyzja polityczna) żaden model nie przewidzi.

## Gdy coś nie działa
- „brak/za mało danych: XYZ” → zły symbol albo instrument za młody (potrzeba ponad ~300 dni historii).
- Yahoo czasem chwilowo blokuje zbyt wiele zapytań. Skaner sam ponawia próby; w razie czego uruchom go ponownie po kilku minutach.
- „analiza AI nie powiodła się” → sprawdź klucz w klucz_api.txt i saldo na koncie Anthropic. Skaner wtedy użyje słownika.

Uwaga: metale, ropa i indeksy liczone są z kontraktów terminowych (Yahoo), więc kurs może się nieznacznie
różnić od CFD w xStation. Kierunek i wskaźniki są praktycznie takie same.

To narzędzie analityczne, a nie rekomendacja inwestycyjna. CFD, surowce i kryptowaluty są wysoce ryzykowne.
