@echo off
cd /d "%~dp0"
set PYTHONUTF8=1
.venv\Scripts\python.exe -m hotdeal.manual_test > data\manual_test.txt 2>&1
