param([ValidateRange(0,3600)][int]$SoakSeconds=0)
$ErrorActionPreference='Stop'
$Root=Split-Path -Parent $PSScriptRoot
$Temp=Join-Path ([System.IO.Path]::GetTempPath()) ('kinetiq-phase7-' + [guid]::NewGuid().ToString('N'))
Push-Location $Root
try {
    if ($SoakSeconds -gt 0 -and $SoakSeconds -lt 10) { throw 'SoakSeconds must be 0 or at least 10.' }
    if (Get-NetTCPConnection -LocalPort 3000,8000 -State Listen -ErrorAction SilentlyContinue) { throw 'Stop KINETIQ before verification.' }
    & (Join-Path $Root 'scripts\verify-phase6.ps1')
    $Tsc=Join-Path $Root 'node_modules\.bin\tsc.cmd'
    & $Tsc apps/web/src/features/vision/stability.ts --strict --target es2020 --module commonjs --skipLibCheck --outDir $Temp
    if ($LASTEXITCODE -ne 0) { throw 'Phase 7 stability compilation failed.' }
    & node tests/phase7-stability.test.cjs (Join-Path $Temp 'stability.js')
    if ($LASTEXITCODE -ne 0) { throw 'Phase 7 filter tests failed.' }
    if ($SoakSeconds -gt 0) {
        & '.\.venv\Scripts\python.exe' scripts/phase7_soak.py --seconds $SoakSeconds
        if ($LASTEXITCODE -ne 0) { throw 'Standalone live-model soak failed; inspect reports\phase7.' }
    }
    Write-Host 'Phase 7A automated checks passed. Complete live webcam/browser acceptance before Phase 8.' -ForegroundColor Green
} finally {
    if (Test-Path -LiteralPath $Temp) { Remove-Item -LiteralPath $Temp -Recurse -Force }
    Pop-Location
}
