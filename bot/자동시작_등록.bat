@echo off
chcp 65001 >nul
set "SU=%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup"
(
echo @echo off
echo timeout /t 60 /nobreak ^>nul
echo start "후추AI 핫딜 봇" /min cmd /c "%~dp09_hotdeal_run.bat"
) > "%SU%\hotdeal_bot_start.bat"
echo 자동 시작 등록 완료: "%SU%\hotdeal_bot_start.bat"
type "%SU%\hotdeal_bot_start.bat" > "%~dp0data\autostart.txt"
