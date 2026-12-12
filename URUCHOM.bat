@echo off
chcp 65001 >nul
cd /d "%~dp0"
rem === USTAW WALUTĘ SWOJEGO KONTA W XTB (PLN, EUR, USD...) ===
set WALUTA=PLN
set PY=python
where python >nul 2>nul || set PY=py
%PY% --version >nul 2>nul || (
  echo Nie znaleziono Pythona. Zainstaluj go z https://www.python.org/downloads/
  echo i zaznacz "Add python.exe to PATH". Potem uruchom ten plik ponownie.
  pause
  exit /b 1
)
echo Sprawdzam biblioteki...
%PY% -m pip install -q --disable-pip-version-check -r requirements.txt
echo.
%PY% skaner.py --waluta-konta %WALUTA% %*
echo.
pause
