param([switch]$Benchmark)
$ErrorActionPreference='Stop'
$Root=Split-Path -Parent $PSScriptRoot
$Temp=Join-Path ([System.IO.Path]::GetTempPath()) ('kinetiq-phase10-'+[guid]::NewGuid().ToString('N'))
Push-Location $Root
try {
    & "$PSScriptRoot/verify-phase9.ps1" -Benchmark:$Benchmark
    & (Join-Path $Root 'node_modules/.bin/tsc.cmd') apps/web/src/features/vision/benchmark.ts --strict --target es2020 --module commonjs --skipLibCheck --outDir $Temp
    if($LASTEXITCODE -ne 0){throw 'Phase 10 benchmark compilation failed.'}
    & node tests/phase10-tracking.test.cjs (Join-Path $Temp 'gesture.js')
    if($LASTEXITCODE -ne 0){throw 'Phase 10 tracking regression failed.'}
    Write-Host 'Phase 10 automated checks passed. Complete the local camera acceptance in docs/PHASE10.md.' -ForegroundColor Green
} finally {
    if(Test-Path -LiteralPath $Temp){Remove-Item -LiteralPath $Temp -Recurse -Force}
    Pop-Location
}
