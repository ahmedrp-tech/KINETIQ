$ErrorActionPreference = 'Stop'
Set-Location (Split-Path -Parent $PSScriptRoot)
if (-not (Test-Path 'apps/web/public/vision/hand_landmarker.task')) { throw 'Phase 4 model missing; run Phase 4 setup first.' }
& .\scripts\verify-hardening.ps1
Write-Host 'Phase 5 static verification complete. Live camera/gesture validation required.' -ForegroundColor Green
