@echo off
chcp 65001 >nul
cd /d "%~dp0"
(
echo === java ===
where java
java -version 2^>^&1
echo === Android Studio jbr ===
dir /b "C:\Program Files\Android\Android Studio\jbr\bin\java.exe"
dir /b "%LOCALAPPDATA%\Programs\Android Studio\jbr\bin\java.exe"
echo === SDK ===
echo %ANDROID_HOME% %ANDROID_SDK_ROOT%
dir /b "%LOCALAPPDATA%\Android\Sdk"
dir /b "%LOCALAPPDATA%\Android\Sdk\platforms"
dir /b "%LOCALAPPDATA%\Android\Sdk\build-tools"
dir /b "%LOCALAPPDATA%\Android\Sdk\platform-tools\adb.exe"
echo === gradle cache ===
dir /b "%USERPROFILE%\.gradle\wrapper\dists"
echo === node ===
node -v
) > env.txt 2>&1
