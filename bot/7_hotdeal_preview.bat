@echo off
chcp 65001 >nul
cd /d "%~dp0"
set PYTHONUTF8=1
.venv\Scripts\python.exe -m hotdeal.runner --preview > data\preview.txt 2>&1
type data\preview.txt
pause
