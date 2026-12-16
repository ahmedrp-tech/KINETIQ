$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $PSScriptRoot
$Temp = Join-Path ([System.IO.Path]::GetTempPath()) ('kinetiq-gesture-' + [guid]::NewGuid().ToString('N'))
Push-Location $Root
try {
    $Tsc = Join-Path $Root 'node_modules\.bin\tsc.cmd'
    if (-not (Test-Path -LiteralPath $Tsc)) { throw 'Existing TypeScript install missing. Restore the existing npm dependencies.' }
    & $Tsc apps/web/src/features/vision/gesture.ts --strict --target es2020 --module commonjs --skipLibCheck --outDir $Temp
    if ($LASTEXITCODE -ne 0) { throw 'Gesture compile failed' }
    & node tests/gesture-hardening.test.cjs (Join-Path $Temp 'gesture.js')
    if ($LASTEXITCODE -ne 0) { throw 'Gesture regression tests failed' }
    & (Join-Path $Root 'scripts\verify-hardening.ps1')
    Write-Host 'Static/automated verification completed; live camera and MuJoCo acceptance still required.' -ForegroundColor Green
} finally {
    if (Test-Path -LiteralPath $Temp) { Remove-Item -LiteralPath $Temp -Recurse -Force }
    Pop-Location
}
