[CmdletBinding()]
param()
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Push-Location $Root

try {
    Write-Host "Checking Windows prerequisites..." -ForegroundColor Cyan
    $nodeText = (node --version).Trim().TrimStart("v")
    $nodeParts = $nodeText.Split(".")
    $nodeMajor = [int]$nodeParts[0]
    $nodeMinor = [int]$nodeParts[1]
    if ($nodeMajor -ne 26) {
        Write-Warning "Node.js 26.x Active LTS is the project baseline; detected $nodeText. The documented Next.js minimum is still 20.9."
    }
    if ($nodeMajor -lt 20 -or ($nodeMajor -eq 20 -and $nodeMinor -lt 9)) {
        throw "Next.js requires Node.js >=20.9. Install Node.js 26.x LTS (26.13.0 reference)."
    }

    $pythonVersion = (py -3.11 -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')").Trim()
    if ($pythonVersion -ne "3.11") {
        throw "Python 3.11 x64 is required. Detected $pythonVersion."
    }

    if (-not (Test-Path ".venv\Scripts\python.exe")) {
        py -3.11 -m venv .venv
    }

    & ".venv\Scripts\python.exe" -m pip install --upgrade pip
    & ".venv\Scripts\python.exe" -m pip install -e ".\services\backend[dev]"
    if ($LASTEXITCODE -ne 0) { throw "Python dependency installation failed." }

    npm install
    if ($LASTEXITCODE -ne 0) { throw "npm install failed." }

    & "$PSScriptRoot\fetch_menagerie.ps1"
    if ($LASTEXITCODE -ne 0) { throw "Menagerie fetch/pin failed." }

    $Scene = Join-Path $Root "vendor\mujoco_menagerie\universal_robots_ur5e\scene.xml"
    New-Item -ItemType Directory -Force -Path "services\backend\models\ur5e\generated" | Out-Null
& ".venv\Scripts\python.exe" "services\backend\app\model_limits.py" --scene $Scene --output "services\backend\models\ur5e\generated\compiled_limits.json"

    New-Item -ItemType Directory -Force -Path "reports\environment" | Out-Null
    & ".venv\Scripts\python.exe" -m pip freeze | Set-Content "reports\environment\requirements-windows-py311.lock.txt"
    node --version | Set-Content "reports\environment\node-version.txt"
    py -3.11 --version | Set-Content "reports\environment\python-version.txt"

    Write-Host "`nSetup completed. Review services\backend\models\ur5e\generated\compiled_limits.json and vendor\menagerie.lock.json." -ForegroundColor Green
} finally {
    Pop-Location
}
