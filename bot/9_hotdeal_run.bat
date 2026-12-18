@echo off
chcp 65001 >nul
cd /d "%~dp0"
set PYTHONUTF8=1
title 후추AI 핫딜 봇 (이 창을 닫으면 봇이 꺼져요)
:loop
.venv\Scripts\python.exe -m hotdeal.runner
echo [%date% %time%] 봇이 멈춰서 60초 뒤 다시 켭니다
timeout /t 60 /nobreak >nul
goto loop
