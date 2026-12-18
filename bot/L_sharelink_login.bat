@echo off
chcp 65001 >nul
cd /d "%~dp0"
set PYTHONUTF8=1
if not exist .venv\Scripts\python.exe py -m venv .venv
.venv\Scripts\python.exe -m pip install -q -r requirements-hotdeal.txt
.venv\Scripts\python.exe -m hotdeal.runner --login
pause
