@echo off
chcp 65001 >nul
cd /d "%~dp0"
set PYTHONUTF8=1
.venv\Scripts\python.exe -m hotdeal.slack_test > data\slack_test.txt 2>&1
type data\slack_test.txt
pause
