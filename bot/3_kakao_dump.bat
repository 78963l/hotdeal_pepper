@echo off
chcp 65001 >nul
cd /d %~dp0
call .venv\Scripts\activate.bat
echo Open the jangbogi chat room on the phone first, then press any key.
pause
python scripts\kakao_check.py dump
echo Saved to logs folder.
pause
