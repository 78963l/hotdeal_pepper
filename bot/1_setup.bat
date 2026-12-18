@echo off
chcp 65001 >nul
cd /d %~dp0
echo ============================================
echo  [1/4] Python 3.12 check
echo ============================================
py -3.12 --version >nul 2>&1
if errorlevel 1 (
  echo Python 3.12 not found. Installing with winget...
  winget install --exact --id Python.Python.3.12 --accept-source-agreements --accept-package-agreements
  echo.
  echo *** Python installed. Close this window and run 1_setup.bat again. ***
  pause
  exit /b
)
echo ============================================
echo  [2/4] scrcpy + adb install (winget)
echo ============================================
where scrcpy >nul 2>&1
if errorlevel 1 (
  winget install --exact --id Genymobile.scrcpy --accept-source-agreements --accept-package-agreements
) else (
  echo scrcpy already installed.
)
echo ============================================
echo  [3/4] Python venv + packages
echo ============================================
if not exist .venv py -3.12 -m venv .venv
call .venv\Scripts\activate.bat
python -m pip install --upgrade pip
pip install -r requirements.txt
echo ============================================
echo  [4/4] Playwright chromium
echo ============================================
playwright install chromium
echo.
echo ============ DONE ============
echo If scrcpy was just installed, close this window first,
echo then run 2_scrcpy.bat
pause
