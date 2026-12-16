[CmdletBinding()]
param()
$ErrorActionPreference = "Continue"
$Root = Split-Path -Parent $PSScriptRoot

Write-Host "`n=== KINETIQ Environment Doctor ===" -ForegroundColor Cyan
Write-Host "OS: $([System.Environment]::OSVersion.VersionString)"
Write-Host "Computer: $env:COMPUTERNAME"
Write-Host "`nNode:"
node --version
npm --version
Write-Host "`nPython:"
py -3.11 --version
Write-Host "`nGit:"
git --version
Write-Host "`nCPU:"
Get-CimInstance Win32_Processor | Select-Object -First 1 Name, NumberOfCores, NumberOfLogicalProcessors | Format-List
Write-Host "RAM:"
$os = Get-CimInstance Win32_OperatingSystem
"{0:N1} GB total" -f ($os.TotalVisibleMemorySize / 1MB)
Write-Host "`nGPU:"
Get-CimInstance Win32_VideoController | Select-Object Name, AdapterRAM | Format-Table -AutoSize
Write-Host "`nPorts:"
foreach ($Port in @(3000,8000)) {
    $listener = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue
    if ($listener) { Write-Host "$Port LISTENING" -ForegroundColor Yellow }
    else { Write-Host "$Port available" -ForegroundColor Green }
}
Write-Host "`nMenagerie lock:"
$lock = Join-Path $Root "vendor\menagerie.lock.json"
if (Test-Path $lock) { Get-Content $lock -Raw }
else { Write-Host "Not pinned yet. Run setup.ps1." -ForegroundColor Yellow }
