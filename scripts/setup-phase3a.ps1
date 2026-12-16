$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $PSScriptRoot
Push-Location $Root
try {
    & '.\.venv\Scripts\python.exe' scripts/export_ur5e_visual.py
    if ($LASTEXITCODE -ne 0) { throw 'UR5e visual export failed' }
    & "$PSScriptRoot\verify-hardening.ps1"
    Write-Host 'Phase 3A visual pipeline checks complete. Live acceptance required.' -ForegroundColor Green
} finally { Pop-Location }
