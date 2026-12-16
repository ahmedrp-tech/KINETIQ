[CmdletBinding()]
param()
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
$Out = Join-Path $Root "reports\environment"
New-Item -ItemType Directory -Force -Path $Out | Out-Null

$inventory = [ordered]@{
    captured_utc = (Get-Date).ToUniversalTime().ToString("o")
    computer = $env:COMPUTERNAME
    os = (Get-CimInstance Win32_OperatingSystem).Caption
    os_version = [System.Environment]::OSVersion.VersionString
    cpu = (Get-CimInstance Win32_Processor | Select-Object -First 1 -ExpandProperty Name)
    logical_processors = (Get-CimInstance Win32_Processor | Select-Object -First 1 -ExpandProperty NumberOfLogicalProcessors)
    total_ram_gb = [math]::Round(((Get-CimInstance Win32_OperatingSystem).TotalVisibleMemorySize / 1MB), 2)
    gpu = @((Get-CimInstance Win32_VideoController | Select-Object -ExpandProperty Name))
    node = (node --version)
    python = (py -3.11 --version 2>&1 | Out-String).Trim()
    git = (git --version)
}
$inventory | ConvertTo-Json -Depth 5 | Set-Content (Join-Path $Out "machine-inventory.json")
Write-Host "Saved reports\environment\machine-inventory.json"
