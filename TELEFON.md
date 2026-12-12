# Skaner na telefonie – bez komputera

Skaner działa sam w chmurze GitHuba (za darmo), w dni robocze wieczorem po zamknięciu giełd i rano przed otwarciem.
Raport otwierasz na telefonie jak aplikację, a najlepsze okazje przychodzą jako powiadomienie.
Konfiguracja zajmuje ok. 15 minut. Łatwiej zrobić ją raz na komputerze, ale da się też w przeglądarce telefonu.

## 1. Konto i repozytorium na GitHubie
1. Załóż darmowe konto na https://github.com
2. Kliknij **+** → **New repository**. Nazwa np. `skaner`, ustaw **Public** i kliknij **Create repository**.
   (Publiczne repozytorium daje darmową stronę z raportem. Widać w nim tylko listę instrumentów i raporty –
   żadnych Twoich danych, klucz API pozostaje tajny.)
3. Kliknij **uploading an existing file** i przeciągnij wszystkie pliki z folderu skanera:
   `skaner.py`, `watchlist.txt`, `requirements.txt`, `ikona.png`, `INSTRUKCJA.md`, `TELEFON.md`. Kliknij **Commit changes**.

## 2. Plik automatu
Ukryty folder `.github` często nie przechodzi przez przeciąganie, więc utwórz go ręcznie:
1. W repozytorium kliknij **Add file** → **Create new file**.
2. Jako nazwę wpisz dokładnie: `.github/workflows/skaner.yml`
3. Wklej zawartość pliku `skaner.yml` z folderu `.github/workflows` (otwórz go w Notatniku) i kliknij **Commit changes**.

## 3. Ustawienia (Settings repozytorium)
- **Settings → Secrets and variables → Actions → New repository secret**
  - `ANTHROPIC_API_KEY` – Twój klucz do analizy newsów przez AI (opcjonalnie, ale zalecane).
  - `NTFY_TOPIC` – wymyślona, trudna do zgadnięcia nazwa kanału powiadomień, np. `skaner-ania-7k2p9x`.
- Ta sama strona, zakładka **Variables → New repository variable**: `WALUTA` = waluta konta w XTB (PLN, EUR…).
- **Settings → Actions → General → Workflow permissions** → zaznacz **Read and write permissions** → Save.
- **Settings → Pages** → Source: **Deploy from a branch**, Branch: **main**, folder **/docs** → Save.
  (Opcja pojawi się po pierwszym uruchomieniu skanera, gdy powstanie folder `docs`.)

## 4. Pierwsze uruchomienie
Zakładka **Actions** → **Skaner XTB** → **Run workflow**. Pierwszy przebieg trwa ok. 15–25 minut.
Potem włącz Pages (punkt 3). Raport będzie pod adresem:
`https://TWOJA-NAZWA.github.io/skaner/`

## 5. Na telefonie
- **Aplikacja z ikoną:** otwórz ten adres w przeglądarce.
  iPhone (Safari): przycisk Udostępnij → **Do ekranu początkowego**. Android (Chrome): menu ⋮ → **Dodaj do ekranu głównego**.
- **Powiadomienia:** zainstaluj darmową aplikację **ntfy** (App Store / Google Play), dodaj subskrypcję
  i wpisz tę samą nazwę kanału co w `NTFY_TOPIC`. Po każdym skanie przyjdzie lista najlepszych okazji,
  a kliknięcie otworzy raport.
- **Skan na żądanie z telefonu:** aplikacja GitHub (lub strona) → repozytorium → Actions → Skaner XTB → Run workflow.
- **Zmiana listy instrumentów:** otwórz `watchlist.txt` w repozytorium → ikona ołówka → edytuj → Commit.

## Dobrze wiedzieć
- Za darmo: GitHub Actions dla repozytoriów publicznych nie ma limitu minut; ntfy jest bezpłatne.
- Niektóre źródła (np. Reddit, Binance) bywają zablokowane dla serwerów GitHuba – skaner wtedy je pomija,
  reszta działa normalnie. Na komputerze w domu zadziała wszystko.
- Godziny: GitHub liczy czas w UTC, więc zimą skan jest o 22:40 i 6:15, latem godzinę później.
  Uruchomienie bywa opóźnione o kilkanaście minut, gdy serwery są obciążone.
- Wersja na komputer (URUCHOM.bat) nadal działa – możesz używać obu.
