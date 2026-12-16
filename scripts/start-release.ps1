$ErrorActionPreference='Stop'
$Root=Split-Path -Parent $PSScriptRoot
Push-Location $Root
$Started=@()
try {
    $PidFile='data/pids/kinetiq-processes.json'
    if((Test-Path $PidFile) -or (Get-NetTCPConnection -LocalPort 3000,8000 -State Listen -ErrorAction SilentlyContinue)){throw 'Already running or ports occupied. Stop the current instance first.'}
    if(!(Test-Path 'apps/web/.next/BUILD_ID')){throw 'Run verify-phase10.ps1 before starting.'}
    New-Item -ItemType Directory -Force -Path 'data/logs','data/pids' | Out-Null
    $Backend=Start-Process -FilePath "$Root/.venv/Scripts/python.exe" -ArgumentList '-m uvicorn app.main:app --host 127.0.0.1 --port 8000' -WorkingDirectory "$Root/services/backend" -RedirectStandardOutput "$Root/data/logs/backend.out.log" -RedirectStandardError "$Root/data/logs/backend.err.log" -WindowStyle Hidden -PassThru
    $Started+=$Backend
    $Next=Join-Path $Root 'node_modules/next/dist/bin/next'
    if(!(Test-Path $Next)){$Next=Join-Path $Root 'apps/web/node_modules/next/dist/bin/next'}
    $Frontend=Start-Process -FilePath 'node.exe' -ArgumentList @(('"{0}"' -f $Next),'start','--hostname','127.0.0.1','--port','3000') -WorkingDirectory "$Root/apps/web" -RedirectStandardOutput "$Root/data/logs/frontend.out.log" -RedirectStandardError "$Root/data/logs/frontend.err.log" -WindowStyle Hidden -PassThru
    $Started+=$Frontend
    $Ready=$false
    for($i=0;$i -lt 40;$i++){
        if($Backend.HasExited -or $Frontend.HasExited){throw 'Service exited. Inspect data/logs.'}
        try {
            $Health=Invoke-RestMethod 'http://127.0.0.1:8000/api/health' -TimeoutSec 2
            $Page=Invoke-WebRequest 'http://127.0.0.1:3000/' -UseBasicParsing -TimeoutSec 2
            if($Health.status -eq 'ok' -and $Page.StatusCode -eq 200 -and $Page.Content -match 'KINETIQ'){$Ready=$true;break}
        }catch{}
        Start-Sleep -Milliseconds 500
    }
    if(!$Ready){throw 'Readiness timeout. Inspect data/logs.'}
    @{backend=$Backend.Id;frontend=$Frontend.Id} | ConvertTo-Json | Set-Content $PidFile
} catch {
    foreach($Process in $Started){if(!$Process.HasExited){& taskkill.exe /PID $Process.Id /T /F | Out-Null}}
    throw
} finally {Pop-Location}
Start-Process 'http://127.0.0.1:3000/'
