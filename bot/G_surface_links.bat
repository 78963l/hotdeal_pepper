@echo off
cd /d "%~dp0"
set PYTHONUTF8=1
.venv\Scripts\python.exe -m hotdeal.surface_links > data\surface_links.txt 2>&1
