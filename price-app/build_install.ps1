$ErrorActionPreference = "Continue"
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
Set-Location $PSScriptRoot
function Say($m) { Write-Host "[$(Get-Date -Format HH:mm:ss)] $m" }

# 1) JDK 17+ (jvm.cfg 까지 온전한 것만, 없으면 Temurin 17 내려받기)
$cands = @("$PSScriptRoot\tools\jdk", "C:\Program Files\Android\Android Studio\jbr", "$env:LOCALAPPDATA\Programs\Android Studio\jbr", $env:JAVA_HOME)
$cands += Get-ChildItem "C:\Program Files\Java","C:\Program Files\Eclipse Adoptium","C:\Program Files\Microsoft","C:\Program Files\Zulu" -Directory -ErrorAction SilentlyContinue | ForEach-Object { $_.FullName }
$jdk = $null
foreach ($c in $cands) {
  if (-not $c -or -not (Test-Path "$c\bin\java.exe") -or -not (Test-Path "$c\lib\jvm.cfg")) { continue }
  $v = (cmd /c "`"$c\bin\java.exe`" -version 2>&1" | Out-String)
  if ($v -match 'version "(\d+)') { if ([int]$matches[1] -ge 17 -and [int]$matches[1] -le 21) { $jdk = $c; break } }
}
if (-not $jdk) {
  Say "쓸 수 있는 JDK가 없어 Temurin 17 내려받는 중..."
  New-Item -ItemType Directory -Force tools | Out-Null
  Invoke-WebRequest -ErrorAction Stop -UseBasicParsing "https://api.adoptium.net/v3/binary/latest/17/ga/windows/x64/jdk/hotspot/normal/eclipse" -OutFile tools\jdk.zip
  Expand-Archive tools\jdk.zip -DestinationPath tools\jdk_tmp -Force -ErrorAction Stop
  $inner = Get-ChildItem tools\jdk_tmp -Directory | Select-Object -First 1
  if (Test-Path tools\jdk) { Remove-Item tools\jdk -Recurse -Force }
  Move-Item $inner.FullName tools\jdk
  Remove-Item tools\jdk_tmp, tools\jdk.zip -Recurse -Force
  $jdk = "$PSScriptRoot\tools\jdk"
}
$env:JAVA_HOME = $jdk; $env:Path = "$env:JAVA_HOME\bin;$env:Path"
Say "JAVA_HOME = $env:JAVA_HOME"

# 2) SDK
$sdk = @($env:ANDROID_HOME, $env:ANDROID_SDK_ROOT, "$env:LOCALAPPDATA\Android\Sdk") | Where-Object { $_ -and (Test-Path "$_\platforms") } | Select-Object -First 1
if (-not $sdk) { throw "Android SDK를 못 찾았어요" }
"sdk.dir=" + ($sdk -replace '\\','\\') | Set-Content -Encoding ASCII local.properties
$plat = Get-ChildItem "$sdk\platforms" -Directory | ForEach-Object { if ($_.Name -match '^android-(\d+)$') { [int]$matches[1] } } | Sort-Object -Descending | Select-Object -First 1
if (-not $plat) { $plat = 35 }
if ($plat -gt 35) { $plat = 35; if (-not (Test-Path "$sdk\platforms\android-35")) { $plat = (Get-ChildItem "$sdk\platforms" -Directory | ForEach-Object { if ($_.Name -match '^android-(\d+)$') { [int]$matches[1] } } | Sort-Object -Descending | Select-Object -First 1) } }
Say "SDK = $sdk / compileSdk = $plat"

# 3) Slack 설정을 앱 assets 로 (jangbogi-bot\.env 에서)
$root = Split-Path $PSScriptRoot -Parent
$envFile = @("$PSScriptRoot\slack.env", "$root\bot\.env", "D:\ai\jangbogi-bot\.env") | Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $envFile) { throw "Slack 설정 파일이 없어요. price-app\slack.env.example 을 slack.env 로 복사하고 토큰을 넣어 주세요" }
Say "Slack 설정 읽는 곳: $envFile"
$lines = Get-Content $envFile -Encoding UTF8 | ForEach-Object { $_.TrimStart([char]0xFEFF) } | Where-Object { $_ -match '^(SLACK_BOT_TOKEN|SLACK_CHANNEL_ID)=' }
New-Item -ItemType Directory -Force app\src\main\assets | Out-Null
[IO.File]::WriteAllLines("$PSScriptRoot\app\src\main\assets\config.properties", [string[]]$lines, (New-Object Text.UTF8Encoding $false))
Say "Slack 설정 $($lines.Count)개 복사"

# 4) Gradle (없으면 내려받기)
$gv = "8.7"; $gdir = "$PSScriptRoot\tools\gradle-$gv"
if (-not (Test-Path "$gdir\bin\gradle.bat")) {
  Say "Gradle $gv 내려받는 중..."
  New-Item -ItemType Directory -Force tools | Out-Null
  Invoke-WebRequest -ErrorAction Stop -UseBasicParsing "https://services.gradle.org/distributions/gradle-$gv-bin.zip" -OutFile tools\gradle.zip
  Expand-Archive tools\gradle.zip -DestinationPath tools -Force -ErrorAction Stop
  Remove-Item tools\gradle.zip
}
Say "빌드 시작 (처음엔 몇 분 걸려요)"
& "$gdir\bin\gradle.bat" assembleDebug "-PhuchuCompileSdk=$plat" --no-daemon -q --console=plain
if ($LASTEXITCODE -ne 0) { throw "빌드 실패" }
$apk = "app\build\outputs\apk\debug\app-debug.apk"
Say "빌드 완료: $apk"

# 5) 본폰에 설치
$adb = "$sdk\platform-tools\adb.exe"
# adb 서버를 따로 띄워서 이 로그 파일 핸들을 물려받지 않게 함
Start-Process -FilePath $adb -ArgumentList "start-server" -WindowStyle Hidden
Start-Sleep -Seconds 3
$devs = & $adb devices | Select-String "\tdevice$" | ForEach-Object { ($_ -split "\t")[0] }
Say "연결된 폰: $($devs -join ', ')"
$target = $devs | Where-Object { $_ -eq "RFKL901BMQZ" } | Select-Object -First 1
if (-not $target) { throw "본폰(RFKL901BMQZ)이 연결돼 있지 않아요" }
& $adb -s $target install -r $apk
if ($LASTEXITCODE -ne 0) { throw "설치 실패 (위 adb 메시지 확인)" }
Say "설치 끝"
