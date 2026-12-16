$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $PSScriptRoot
Push-Location $Root
try {
    npm install --workspace @kinetiq/web --save-exact three@0.180.0
    if ($LASTEXITCODE -ne 0) { throw 'Three.js install failed' }
    npm install --workspace @kinetiq/web --save-dev --save-exact @types/three@0.180.0
    if ($LASTEXITCODE -ne 0) { throw 'Three.js types install failed' }
    & "$PSScriptRoot\verify-hardening.ps1"
    Write-Host 'Phase 2 static checks complete; run live acceptance next.' -ForegroundColor Green
} finally { Pop-Location }
