$ErrorActionPreference='Stop'
$Root=Split-Path -Parent $PSScriptRoot
Push-Location $Root
try {
    $Scene=Join-Path $Root 'vendor\mujoco_menagerie\universal_robots_ur5e\scene.xml'
    if (!(Test-Path -LiteralPath $Scene)) { throw 'Pinned UR5e assets missing; Phase 6 live-model checks cannot pass.' }
    & (Join-Path $Root 'scripts\verify-phase5-advanced.ps1')
    Write-Host 'Phase 6 automated verification complete. Perform manual and webcam acceptance from docs\PHASE6_ADVANCED_ROBOTICS.md.' -ForegroundColor Green
} finally { Pop-Location }
