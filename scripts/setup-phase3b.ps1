$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $PSScriptRoot
Push-Location $Root
try {
    & "$PSScriptRoot\verify-hardening.ps1"
    Write-Host 'Phase 3B automated checks finished. Live IK/grasp and collision acceptance still required.' -ForegroundColor Green
} finally { Pop-Location }
