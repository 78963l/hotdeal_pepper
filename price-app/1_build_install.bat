@echo off
chcp 65001 >nul
cd /d "%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -File build_install.ps1 > build_log.txt 2>&1
type build_log.txt
