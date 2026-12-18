@echo off
cd /d "%~dp0"
set PYTHONUTF8=1
.venv\Scripts\python.exe -m hotdeal.slack_price_test > data\slack_price_test.txt 2>&1
