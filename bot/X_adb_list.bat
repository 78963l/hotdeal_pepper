@echo off
cd /d "%~dp0"
set PYTHONUTF8=1
.venv\Scripts\python.exe -m hotdeal.adb_list > data\adb_list.txt 2>&1
