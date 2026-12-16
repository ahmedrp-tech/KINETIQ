[CmdletBinding()]
param()
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Push-Location $Root

try {
    if (-not (Test-Path ".venv\Scripts\python.exe")) { throw "Run scripts\setup.ps1 first." }
    if (-not (Test-Path "node_modules")) { throw "Frontend dependencies missing. Run scripts\setup.ps1 first." }

    New-Item -ItemType Directory -Force -Path "data\logs","data\pids" | Out-Null

    $Backend = Start-Process -FilePath (Join-Path $Root ".venv\Scripts\python.exe") `
        -ArgumentList @("-m","uvicorn","app.main:app","--host","127.0.0.1","--port","8000") `
        -WorkingDirectory (Join-Path $Root "services\backend") `
        -RedirectStandardOutput (Join-Path $Root "data\logs\backend.out.log") `
        -RedirectStandardError (Join-Path $Root "data\logs\backend.err.log") `
        -PassThru -WindowStyle Hidden

    $Frontend = Start-Process -FilePath "cmd.exe" `
        -ArgumentList @("/c","npm run dev") `
        -WorkingDirectory $Root `
        -RedirectStandardOutput (Join-Path $Root "data\logs\frontend.out.log") `
        -RedirectStandardError (Join-Path $Root "data\logs\frontend.err.log") `
        -PassThru -WindowStyle Hidden

    @{ backend = $Backend.Id; frontend = $Frontend.Id } |
        ConvertTo-Json | Set-Content (Join-Path $Root "data\pids\kinetiq-processes.json")

    $ready = $false
    for ($i=0; $i -lt 30; $i++) {
        try {
            $response = Invoke-RestMethod "http://127.0.0.1:8000/api/health" -TimeoutSec 2
            if ($response.status -eq "ok") { $ready = $true; break }
        } catch { Start-Sleep -Milliseconds 500 }
    }
    if (-not $ready) { throw "Backend did not become healthy. Check data\logs\backend.err.log." }

    Write-Host "Backend ready: http://127.0.0.1:8000" -ForegroundColor Green
    Write-Host "Frontend: http://127.0.0.1:3000"
    Start-Process "http://127.0.0.1:3000"
} finally {
    Pop-Location
}
