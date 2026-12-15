$ErrorActionPreference = "SilentlyContinue"
$lines = New-Object System.Collections.Generic.List[string]
$lines.Add("BY-HKN - WINDOWS SISTEM KONTROL RAPORU")
$lines.Add("Tarih: $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')")
$lines.Add("")
$os = Get-CimInstance Win32_OperatingSystem
$cpu = Get-CimInstance Win32_Processor | Select-Object -First 1
$cs = Get-CimInstance Win32_ComputerSystem
$disk = Get-CimInstance Win32_LogicalDisk -Filter "DeviceID='C:'"
$lines.Add("WINDOWS: $($os.Caption) / $($os.Version)")
$lines.Add("CPU: $($cpu.Name)")
$lines.Add("CEKIRDEK: $($cpu.NumberOfCores) fiziksel / $($cpu.NumberOfLogicalProcessors) mantiksal")
$lines.Add("RAM: $([math]::Round($cs.TotalPhysicalMemory / 1GB, 1)) GB")
$lines.Add("C DISK BOS: $([math]::Round($disk.FreeSpace / 1GB, 1)) GB / TOPLAM $([math]::Round($disk.Size / 1GB, 1)) GB")
$lines.Add("SANALLASTIRMA (WMI): $($cpu.VirtualizationFirmwareEnabled)")
$lines.Add("HYPERVISOR: $($cs.HypervisorPresent)")
$lines.Add("")
$lines.Add("WSL DURUMU:")
$wsl = wsl.exe --status 2>&1
if ($LASTEXITCODE -eq 0) { $lines.Add(($wsl | Out-String).Trim()) } else { $lines.Add("WSL komutu bulunamadi veya etkin degil.") }
$lines.Add("")
$lines.Add("DOCKER DURUMU:")
$docker = Get-Command docker -ErrorAction SilentlyContinue
if ($docker) {
  $lines.Add("Docker komutu bulundu: $($docker.Source)")
  $di = docker info --format '{{.ServerVersion}}' 2>&1
  if ($LASTEXITCODE -eq 0) { $lines.Add("Docker Engine surumu: $di") } else { $lines.Add("Docker kurulu olabilir ancak Engine calismiyor.") }
} else { $lines.Add("Docker komutu bulunamadi.") }
$lines.Add("")
$lines.Add("NOT: Bu rapor yalnizca donanim/yazilim bilgisi toplar; ayarlari degistirmez, program kurmaz.")
$desktop = [Environment]::GetFolderPath("Desktop")
$out = Join-Path $desktop "BY-HKN-SISTEM-RAPORU.txt"
$lines | Set-Content -Path $out -Encoding UTF8
Write-Host ""
Write-Host "Kontrol tamamlandi. Rapor masaustune kaydedildi:" -ForegroundColor Green
Write-Host $out -ForegroundColor Cyan
Write-Host ""
Read-Host "Kapatmak icin Enter'a basin"