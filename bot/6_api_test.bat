@echo off
chcp 65001 >nul
cd /d "%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\api_test.ps1 > data\api_test_result.txt 2>&1
type data\api_test_result.txt
pause
