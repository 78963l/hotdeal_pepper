@echo off
cd /d "%~dp0"
set PYTHONUTF8=1
.venv\Scripts\python.exe -m hotdeal.push_probe > data\push_probe.txt 2>&1
