$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $PSScriptRoot
Set-Location $RepoRoot

if (-not (Get-Command docker -ErrorAction SilentlyContinue)) {
  throw "Docker komutu bulunamadi."
}
Write-Host "BY-HKN durduruluyor..." -ForegroundColor Yellow
$ids = docker ps -q --filter "label=byhkn.device_id"
if ($ids) {
  Write-Host "Android cihaz konteynerleri durduruluyor..."
  docker stop -t 20 $ids | Out-Null
}
docker compose down
if ($LASTEXITCODE -ne 0) { throw "Docker Compose durdurma hatasi verdi." }
Write-Host "BY-HKN durduruldu. data klasorundeki profil ve raporlar korunur." -ForegroundColor Green
