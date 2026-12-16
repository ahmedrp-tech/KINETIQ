$ErrorActionPreference = 'Stop'
& "$PSScriptRoot\verify-hardening.ps1"
Write-Host 'Automated checks finished. Live drag, watchdog, IK and grasp acceptance still required.'
