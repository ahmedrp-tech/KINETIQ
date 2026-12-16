$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $PSScriptRoot
Push-Location $Root
try {
    npm install --workspace @kinetiq/web --save-exact @mediapipe/tasks-vision@0.10.21
    if ($LASTEXITCODE -ne 0) { throw 'MediaPipe install failed' }
    $Assets = Join-Path $Root 'apps\web\public\vision'
    New-Item -ItemType Directory -Force -Path (Join-Path $Assets 'wasm') | Out-Null
    $Wasm = Join-Path $Root 'node_modules\@mediapipe\tasks-vision\wasm'
    if (-not (Test-Path $Wasm)) { $Wasm = Join-Path $Root 'apps\web\node_modules\@mediapipe\tasks-vision\wasm' }
    Copy-Item -Path "$Wasm\*" -Destination (Join-Path $Assets 'wasm') -Force
    $Model = Join-Path $Assets 'hand_landmarker.task'
    if (-not (Test-Path $Model)) {
        Invoke-WebRequest -UseBasicParsing -Uri 'https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task' -OutFile "$Model.tmp"
        Move-Item "$Model.tmp" $Model -Force
    }
    Get-FileHash $Model -Algorithm SHA256 | Format-List
    & "$PSScriptRoot\verify-hardening.ps1"
    Write-Host 'Phase 4 static checks complete. Live camera and tracking validation required.'
} finally { Pop-Location }
