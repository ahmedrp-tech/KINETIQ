[CmdletBinding()]
param()
$ErrorActionPreference = "Continue"
$Root = Split-Path -Parent $PSScriptRoot
$PidFile = Join-Path $Root "data\pids\kinetiq-processes.json"

if (-not (Test-Path $PidFile)) {
    Write-Host "No KINETIQ PID file found."
    exit 0
}
$Pids = Get-Content $PidFile -Raw | ConvertFrom-Json
foreach ($Id in @($Pids.backend, $Pids.frontend)) {
    if ($Id) {
        & taskkill.exe /PID $Id /T /F 2>$null | Out-Null
    }
}
Remove-Item $PidFile -Force -ErrorAction SilentlyContinue
Write-Host "KINETIQ-launched process trees stopped. Unrelated processes were not targeted."
