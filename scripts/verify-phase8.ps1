param([switch]$Benchmark,[ValidateRange(3,120)][int]$BenchmarkSeconds=12,[ValidateRange(2,10)][int]$BenchmarkRuns=3)
$ErrorActionPreference='Stop'
$Root=Split-Path -Parent $PSScriptRoot
Push-Location $Root
try {
    if (Get-NetTCPConnection -LocalPort 3000,8000 -State Listen -ErrorAction SilentlyContinue) { throw 'Stop KINETIQ before verification.' }
    & (Join-Path $Root 'scripts\verify-phase7.ps1')
    if ($Benchmark) {
        & '.\.venv\Scripts\python.exe' scripts/phase8_benchmark.py --seconds $BenchmarkSeconds --runs $BenchmarkRuns
        if ($LASTEXITCODE -ne 0) { throw 'Phase 8 benchmark fixture failed; inspect reports\phase8.' }
    }
    Write-Host 'Phase 8A automated checks passed. Complete 10 physical trials and replay/browser acceptance from docs\PHASE8_EXPERIMENTS.md.' -ForegroundColor Green
} finally { Pop-Location }
