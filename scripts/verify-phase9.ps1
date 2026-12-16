param([switch]$Benchmark)
$ErrorActionPreference='Stop'
$Root=Split-Path -Parent $PSScriptRoot
Push-Location $Root
try {
    New-Item -ItemType Directory -Force -Path 'reports/environment','reports/phase9' | Out-Null
    if(Get-NetTCPConnection -LocalPort 3000,8000 -State Listen -ErrorAction SilentlyContinue){throw 'Stop KINETIQ first.'}
    & .\.venv\Scripts\python.exe tests/test_release.py
    if($LASTEXITCODE -ne 0){throw "Release regression failed."}
    & .\.venv\Scripts\python.exe tests/test_landing.py
    if($LASTEXITCODE -ne 0){throw 'Landing assets check failed.'}
    & node --test tests/test_nexbot.mjs
    if($LASTEXITCODE -ne 0){throw 'NEXBOT lifecycle check failed.'}
    & .\.venv\Scripts\python.exe scripts/phase9.py check
    if($LASTEXITCODE -ne 0){throw 'Release preflight failed.'}
    & "$PSScriptRoot/verify-phase8.ps1" -Benchmark:$Benchmark
    if(!(Test-Path 'apps/web/.next/BUILD_ID')){throw 'Production build missing.'}
    & .\.venv\Scripts\python.exe scripts/phase9.py report
    if($LASTEXITCODE -ne 0){throw 'Report generation failed.'}
    Write-Host 'Phase 9 automated checks passed. Live acceptance is separate. See docs/PHASE9.md.' -ForegroundColor Green
} finally {Pop-Location}
