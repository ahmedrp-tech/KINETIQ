[CmdletBinding()]
param(
    [int]$DurationSeconds = 12,
    [int]$Runs = 3,
    [string]$OutputPath = "reports\benchmark\thread-process.json"
)
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
$Scene = Join-Path $Root "vendor\mujoco_menagerie\universal_robots_ur5e\scene.xml"
if (-not (Test-Path $Scene)) { throw "UR5e scene missing. Run setup.ps1 first." }
Push-Location $Root
try {
    & ".venv\Scripts\python.exe" "scripts\benchmark_simulation.py" `
        --scene $Scene --duration $DurationSeconds --runs $Runs `
        --output $OutputPath
    if ($LASTEXITCODE -ne 0) { throw "Benchmark failed" }
} finally { Pop-Location }
