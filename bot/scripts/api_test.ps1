# 쉐어링크 Open API 연결 테스트 (키 값은 화면에 출력하지 않음)
$ErrorActionPreference = "Stop"
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$root = Split-Path -Parent $PSScriptRoot
$envMap = @{}
Get-Content (Join-Path $root ".env") -Encoding UTF8 | ForEach-Object {
  if ($_ -match '^\s*([A-Z0-9_]+)\s*=\s*(.*)\s*$') { $envMap[$matches[1]] = $matches[2].Trim().Trim('"') }
}
foreach ($k in "SHARELINK_ACCESS_KEY","SHARELINK_SECRET_KEY","SHARELINK_PUBLISHER_ID") {
  if (-not $envMap[$k]) { Write-Host "[X] .env 에 $k 가 비어 있어요"; exit 1 }
}
$ip = (Invoke-RestMethod "https://api.ipify.org?format=json").ip
Write-Host "[i] 이 PC 공인 IP: $ip"

$body = @{ grant_type="client_credentials"; client_id=$envMap["SHARELINK_ACCESS_KEY"]; client_secret=$envMap["SHARELINK_SECRET_KEY"]; scope="sharelink:read sharelink:write" }
try {
  $tok = Invoke-RestMethod -Method Post -Uri "https://oauth2.cert.toss.im/token" -ContentType "application/x-www-form-urlencoded" -Body $body
  Write-Host "[OK] 1. 토큰 발급 성공 (유효 $($tok.expires_in)초)"
} catch { Write-Host "[X] 1. 토큰 발급 실패: $($_.Exception.Message)"; if ($_.ErrorDetails) { Write-Host $_.ErrorDetails.Message }; exit 1 }
$h = @{ Authorization = "Bearer $($tok.access_token)" }
$base = "https://sharelink.toss.im/openapi"

function Show($name, $r) { Write-Host "[$($r.resultType)] $name"; if ($r.resultType -ne "SUCCESS") { Write-Host ("    " + ($r.error | ConvertTo-Json -Compress)) } }

try { Show "2. health" (Invoke-RestMethod -Uri "$base/health" -Headers $h) } catch { Write-Host "[X] 2. health: $($_.Exception.Message)" }

try {
  $b = Invoke-RestMethod -Uri "$base/products/best-selling?size=3" -Headers $h
  Show "3. 베스트 상품(가격 포함, 인증 필요)" $b
  if ($b.resultType -eq "SUCCESS") { $b.success.items | ForEach-Object { Write-Host ("    #{0} {1} | {2}원 (정가 {3}, {4}%)" -f $_.rank,$_.displayName,$_.displayPrice,$_.originalPrice,$_.discountRate) } }
} catch { Write-Host "[X] 3. best-selling: $($_.Exception.Message)" }

try {
  $payload = @{ tacaItemId = 1112440899; publisherId = $envMap["SHARELINK_PUBLISHER_ID"] } | ConvertTo-Json
  $l = Invoke-RestMethod -Method Post -Uri "$base/links" -Headers $h -ContentType "application/json" -Body $payload
  Show "4. 링크 발급 (숨 물티슈)" $l
  if ($l.resultType -eq "SUCCESS") { Write-Host "    shortUrl: $($l.success.shortUrl)" }
} catch { Write-Host "[X] 4. links: $($_.Exception.Message)" }
