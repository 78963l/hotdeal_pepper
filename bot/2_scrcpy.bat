@echo off
chcp 65001 >nul
cd /d %~dp0
adb devices
scrcpy -S -w --window-title "jangbogi-phone"
if errorlevel 1 pause
