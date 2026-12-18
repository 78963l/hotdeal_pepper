@echo off
cd /d "%~dp0"
set PYTHONUTF8=1
.venv\Scripts\python.exe -u -m hotdeal.flow_post > data\flow_post.txt 2>&1
