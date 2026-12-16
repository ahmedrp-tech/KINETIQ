$ErrorActionPreference='Stop'
$Root=Split-Path -Parent $PSScriptRoot
Push-Location $Root
try {
    foreach($Tool in 'py','node','npm.cmd','git'){Get-Command $Tool -ErrorAction Stop | Out-Null}
    if(!(Test-Path 'vendor/menagerie.lock.json')){throw 'Required model lock missing.'}
    if(!(Test-Path '.venv/Scripts/python.exe')){
        & py -3.11 -m venv .venv
        if($LASTEXITCODE -ne 0){throw 'Python 3.11 x64 is required.'}
    }
    $Python=Join-Path $Root '.venv/Scripts/python.exe'
    & $Python -m pip install -c scripts/windows-constraints.txt -e './services/backend[dev]'
    if($LASTEXITCODE -ne 0){throw 'Python installation failed.'}
    & npm.cmd ci
    if($LASTEXITCODE -ne 0){throw 'npm ci failed.'}
    & "$PSScriptRoot/fetch_menagerie.ps1"
    if($LASTEXITCODE -ne 0){throw 'Pinned model unavailable.'}
    & $Python scripts/export_ur5e_visual.py
    if($LASTEXITCODE -ne 0){throw 'Visual export failed.'}
    $Vision='apps/web/public/vision'
    New-Item -ItemType Directory -Force -Path "$Vision/wasm",'reports/environment','data/logs','data/pids' | Out-Null
    $Wasm='node_modules/@mediapipe/tasks-vision/wasm'
    if(!(Test-Path $Wasm)){$Wasm="apps/web/$Wasm"}
    Copy-Item -Path "$Wasm/*" -Destination "$Vision/wasm" -Force
    $Model="$Vision/hand_landmarker.task"
    if(!(Test-Path $Model)){
        Invoke-WebRequest -UseBasicParsing -Uri 'https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task' -OutFile "$Model.tmp"
        if((Get-Item "$Model.tmp").Length -lt 1000000){throw 'Incomplete hand model.'}
        Move-Item -LiteralPath "$Model.tmp" -Destination $Model
    }
    & "$PSScriptRoot/verify-phase10.ps1"
} finally { Pop-Location }
