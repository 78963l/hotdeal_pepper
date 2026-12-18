@echo off
cd /d "%~dp0"
set PYTHONUTF8=1
.venv\Scripts\python.exe -m hotdeal.fix_first > data\fix.txt 2>&1
.venv\Scripts\python.exe -m hotdeal.export >> data\fix.txt 2>&1
