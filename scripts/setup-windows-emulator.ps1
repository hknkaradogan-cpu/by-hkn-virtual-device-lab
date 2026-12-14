# By-Hkn Windows Android Emulator bootstrap
# Run from an elevated PowerShell in the repository:
# Set-ExecutionPolicy -Scope Process Bypass -Force; .\scripts\setup-windows-emulator.ps1

$ErrorActionPreference = "Stop"
$Sdk = Join-Path $env:LOCALAPPDATA "Android\Sdk"
$Cmdline = Join-Path $Sdk "cmdline-tools\latest\bin"
$SdkManager = Join-Path $Cmdline "sdkmanager.bat"
$AvdManager = Join-Path $Cmdline "avdmanager.bat"
$Emulator = Join-Path $Sdk "emulator\emulator.exe"
$Adb = Join-Path $Sdk "platform-tools\adb.exe"

Write-Host "=== BY-HKN | Windows Android Emulator kurulumu ===" -ForegroundColor Cyan
Write-Host "WSL cekirdegine dokunulmayacak. Docker Desktop ayarlari degistirilmeyecek."

# Check hardware virtualization and Windows hypervisor feature.
# WMI can report VirtualizationFirmwareEnabled incorrectly on some Windows/Hyper-V
# configurations. Task Manager's CPU > Virtualization status is the user-facing check.
$cpu = Get-CimInstance Win32_Processor | Select-Object -First 1
$computer = Get-CimInstance Win32_ComputerSystem
Write-Host ("CPU: " + $cpu.Name)
Write-Host ("WMI VirtualizationFirmwareEnabled: " + $cpu.VirtualizationFirmwareEnabled)
Write-Host ("Hypervisor present: " + $computer.HypervisorPresent)
if ($cpu.VirtualizationFirmwareEnabled -ne $true) {
    Write-Warning "WMI sanallastirma bilgisini dogrulayamadi. Betik burada durdurulmayacak; Windows Gorev Yoneticisi > Performans > CPU bolumunde Sanallastirma Etkin ise devam edilebilir."
}
$feature = Get-WindowsOptionalFeature -Online -FeatureName HypervisorPlatform
if ($feature.State -ne "Enabled") {
    Write-Host "Windows Hypervisor Platform etkinlestiriliyor; yeniden baslatma gerekebilir." -ForegroundColor Yellow
    Enable-WindowsOptionalFeature -Online -FeatureName HypervisorPlatform -All -NoRestart | Out-Null
    Write-Host "WHPX etkinlestirme istegi verildi. Windows'u yeniden baslatip bu betigi tekrar calistir." -ForegroundColor Yellow
    exit 0
}

# Android Studio is already installed by the first-run step. Do not try to
# reinstall it when the command-line tools are missing; install those from SDK Manager.
$SdkManager = Get-ChildItem (Join-Path $Sdk "cmdline-tools") -Filter "sdkmanager.bat" -Recurse -ErrorAction SilentlyContinue |
    Select-Object -First 1 -ExpandProperty FullName
if (-not $SdkManager) {
    Write-Host ""
    Write-Host "Android Studio kurulu; eksik olan SDK Command-line Tools." -ForegroundColor Yellow
    Write-Host "Android Studio > More Actions > SDK Manager > SDK Tools yolunu ac." -ForegroundColor Yellow
    Write-Host "'Android SDK Command-line Tools (latest)' secenegini isaretle ve Apply > OK de." -ForegroundColor Yellow
    Write-Host "Kurulum bitince bu betigi yeniden calistir. Android Studio yeniden kurulmayacak." -ForegroundColor Yellow
    exit 2
}
$Cmdline = Split-Path $SdkManager
$AvdManager = Join-Path $Cmdline "avdmanager.bat"

Write-Host "Android SDK paketleri yukleniyor..." -ForegroundColor Cyan
& $SdkManager --sdk_root=$Sdk "platform-tools" "emulator" "platforms;android-35" "system-images;android-35;google_apis;x86_64"
if ($LASTEXITCODE -ne 0) { throw "SDK paket kurulumu basarisiz." }

Write-Host "Lisanslar kabul ediliyor..." -ForegroundColor Cyan
1..30 | ForEach-Object { "y" } | & $SdkManager --sdk_root=$Sdk --licenses | Out-Null

$env:ANDROID_HOME = $Sdk
$env:ANDROID_SDK_ROOT = $Sdk
if (-not (Test-Path $AvdManager)) { throw "avdmanager bulunamadi." }

$existing = & (Join-Path $Sdk "emulator\emulator.exe") -list-avds
if ($existing -notcontains "ByHkn_API_35") {
    "no" | & $AvdManager create avd --force --name "ByHkn_API_35" --package "system-images;android-35;google_apis;x86_64" --device "pixel_2"
    if ($LASTEXITCODE -ne 0) { throw "AVD olusturulamadi." }
}

Write-Host "Emulator baslatiliyor..." -ForegroundColor Cyan
Start-Process -FilePath $Emulator -ArgumentList @("-avd","ByHkn_API_35","-no-snapshot")
Start-Sleep -Seconds 8
& $Adb devices
Write-Host ""
Write-Host "Kurulum adimi tamamlandi. Emulator penceresi acilmis olmali." -ForegroundColor Green
Write-Host "Not: Bu betik Windows'ta gercek Android AVD baslatir; henuz By-Hkn web panelinin cihaz baslat/durdur akisina bagli degildir."
