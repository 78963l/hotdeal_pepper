@echo off
cd /d "%~dp0"
set PYTHONUTF8=1
powershell -NoProfile -Command "Get-CimInstance Win32_Process | Where-Object { $_.Name -eq 'python.exe' -and $_.CommandLine -like '*hotdeal.flow_test*' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }"
timeout /t 2 /nobreak >nul
.venv\Scripts\python.exe -u -m hotdeal.flow_test > data\flow_test.txt 2>&1
