@echo off
chcp 65001 >nul
cd /d "%~dp0"
taskkill /im adb.exe /f >nul 2>&1
set LOG=build_log.txt
del /q build_log.txt >nul 2>&1
if exist build_log.txt set LOG=build_log_%RANDOM%.txt
echo 로그: %LOG%
powershell -NoProfile -ExecutionPolicy Bypass -File build_install.ps1 > %LOG% 2>&1
type %LOG%
echo.
echo 창을 닫으려면 아무 키나 누르세요
pause >nul
