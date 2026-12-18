@echo off
cd /d "%~dp0"
.venv\Scripts\python.exe -m hotdeal.push_image > data\push.txt 2>&1
