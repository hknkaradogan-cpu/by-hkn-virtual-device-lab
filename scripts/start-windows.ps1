$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $PSScriptRoot
Set-Location $RepoRoot

Write-Host ""
Write-Host " BY-HKN Virtual Device Lab baslatiliyor..." -ForegroundColor Cyan
Write-Host " Var olan WSL cekirdegi ve Docker ayarlari degistirilmeyecek." -ForegroundColor DarkGray

$Docker = Get-Command docker -ErrorAction SilentlyContinue
if (-not $Docker) {
  $DockerExe = Join-Path $env:ProgramFiles "Docker\Docker\resources\bin\docker.exe"
  if (Test-Path $DockerExe) { $env:Path = (Split-Path $DockerExe) + ";" + $env:Path }
}
if (-not (Get-Command docker -ErrorAction SilentlyContinue)) {
  throw "Docker komutu bulunamadi. Docker Desktop kurulumunu kontrol edin."
}

$DockerReady = $false
try {
  docker info *> $null
  $DockerReady = ($LASTEXITCODE -eq 0)
} catch {
  $DockerReady = $false
}
if (-not $DockerReady) {
  $Desktop = Join-Path $env:ProgramFiles "Docker\Docker\Docker Desktop.exe"
  if (Test-Path $Desktop) {
    Write-Host "Docker Desktop aciliyor..." -ForegroundColor Yellow
    Start-Process -FilePath $Desktop
  }
  $Ready = $false
  for ($i = 0; $i -lt 90; $i++) {
    Start-Sleep -Seconds 2
    $ProbeOk = $false
    try {
      docker info *> $null
      $ProbeOk = ($LASTEXITCODE -eq 0)
    } catch {
      $ProbeOk = $false
    }
    if ($ProbeOk) { $Ready = $true; break }
    Write-Host "." -NoNewline
  }
  Write-Host ""
  if (-not $Ready) { throw "Docker Desktop 3 dakika icinde hazir olmadi. Ayarlara dokunmadim; Docker Desktop'i kontrol edin." }
}

if (-not (Test-Path ".env")) {
  Copy-Item ".env.example" ".env"
  $bytes = New-Object byte[] 48
  $rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
  $rng.GetBytes($bytes)
  $secret = [Convert]::ToBase64String($bytes).Replace("/", "x").Replace("+", "y").Replace("=", "")
  $rng.Dispose()
  $lines = Get-Content ".env"
  if ($lines -match "^BYHKN_SECRET_KEY=") {
    $lines = $lines -replace "^BYHKN_SECRET_KEY=.*$", "BYHKN_SECRET_KEY=$secret"
  } else {
    $lines += "BYHKN_SECRET_KEY=$secret"
  }
  Set-Content -Path ".env" -Value $lines -Encoding UTF8
  Write-Host ".env dosyasi guvenli anahtarla olusturuldu." -ForegroundColor Green
}

New-Item -ItemType Directory -Force -Path "data" | Out-Null
Write-Host "Servisler hazirlaniyor (ilk acilis biraz surebilir)..." -ForegroundColor Yellow
docker compose up -d --build
if ($LASTEXITCODE -ne 0) { throw "Docker Compose baslatma hatasi verdi." }

$Port = 8080
$PortLine = Select-String -Path ".env" -Pattern "^BYHKN_PORT=(\d+)" -ErrorAction SilentlyContinue | Select-Object -First 1
if ($PortLine -and $PortLine.Matches[0].Groups[1].Value) { $Port = [int]$PortLine.Matches[0].Groups[1].Value }

$Healthy = $false
for ($i = 0; $i -lt 60; $i++) {
  try {
    $r = Invoke-WebRequest -Uri "http://127.0.0.1:$Port/api/system/health" -UseBasicParsing -TimeoutSec 3
    if ($r.StatusCode -eq 200) { $Healthy = $true; break }
  } catch {}
  Start-Sleep -Seconds 2
}
if (-not $Healthy) { throw "Servisler basladi ancak panel saglik kontrolu yanit vermedi. Docker loglarini kontrol edin." }

$Url = "http://localhost:$Port"
Write-Host ""
Write-Host "BY-HKN hazir: $Url" -ForegroundColor Green
Write-Host "Panel tarayicida aciliyor..." -ForegroundColor Cyan
Start-Process $Url
Write-Host "Kapatmak icin masaustundeki BY-HKN Durdur kisayolunu kullanin."
