@echo off
chcp 65001 >nul
cd /d "%~dp0"
where py >nul 2>nul || winget install -e --id Python.Python.3.12 --accept-package-agreements --accept-source-agreements
if not exist .venv\Scripts\python.exe py -m venv .venv
.venv\Scripts\python.exe -m pip install -U pip
.venv\Scripts\python.exe -m pip install -r requirements-hotdeal.txt
.venv\Scripts\python.exe -m uiautomator2 init
echo.
echo 설치 완료
pause
