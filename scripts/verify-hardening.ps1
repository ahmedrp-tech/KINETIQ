$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $PSScriptRoot
Push-Location $Root
try {
    foreach ($Task in @('lint','typecheck','build')) {
        npm run $Task
        if ($LASTEXITCODE -ne 0) { throw "npm $Task failed" }
    }
    & '.\.venv\Scripts\python.exe' -m pytest services/backend/tests -v
    if ($LASTEXITCODE -ne 0) { throw 'Backend tests failed' }
    & '.\.venv\Scripts\python.exe' -m pip check
    if ($LASTEXITCODE -ne 0) { throw 'pip check failed' }
    if (-not (Test-Path package-lock.json)) { throw 'Missing npm lockfile' }
    $Lock = Get-Content vendor/menagerie.lock.json -Raw | ConvertFrom-Json
    $SHA = (git -C vendor/mujoco_menagerie rev-parse HEAD).Trim()
    if ($LASTEXITCODE -ne 0 -or $SHA -ne $Lock.commit) { throw 'Model commit mismatch' }
    foreach ($Property in $Lock.model_files_sha256.PSObject.Properties) {
        $File = Join-Path 'vendor/mujoco_menagerie/universal_robots_ur5e' $Property.Name
        if ((Get-FileHash -Algorithm SHA256 -LiteralPath $File).Hash.ToLowerInvariant() -ne $Property.Value) { throw "Model file mismatch: $File" }
    }
    npm ls --all --json | Out-File -Encoding utf8 reports/environment/npm-tree.json
    if ($LASTEXITCODE -ne 0) { throw 'npm dependency tree invalid' }
    & '.\.venv\Scripts\python.exe' -m pip freeze | Out-File -Encoding utf8 reports/environment/pip-freeze-hardening.txt
    if ($LASTEXITCODE -ne 0) { throw 'pip freeze failed' }
    Write-Host 'Hardening static checks passed. Live diagnostics and benchmark still required.' -ForegroundColor Green
} finally { Pop-Location }
