[CmdletBinding()]
param()

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
$Vendor = Join-Path $Root "vendor"
$Repo = Join-Path $Vendor "mujoco_menagerie"
$Lock = Join-Path $Vendor "menagerie.lock.json"
$RepoUrl = "https://github.com/google-deepmind/mujoco_menagerie.git"

New-Item -ItemType Directory -Force -Path $Vendor | Out-Null

if (Test-Path $Lock) {
    $Pinned = Get-Content $Lock -Raw | ConvertFrom-Json
    if (-not (Test-Path (Join-Path $Repo ".git"))) {
        git clone $RepoUrl $Repo
    }
    Push-Location $Repo
    try {
        git fetch origin
        git checkout --detach $Pinned.commit
        $Actual = (git rev-parse HEAD).Trim()
        if ($Actual -ne $Pinned.commit) {
            throw "Menagerie SHA mismatch. Expected $($Pinned.commit), got $Actual"
        }
    } finally {
        Pop-Location
    }
} else {
    if (-not (Test-Path (Join-Path $Repo ".git"))) {
        if (Test-Path $Repo) { Remove-Item $Repo -Recurse -Force }
        git clone $RepoUrl $Repo
    } else {
        Push-Location $Repo
        try { git fetch origin; git checkout main; git reset --hard origin/main }
        finally { Pop-Location }
    }
    Push-Location $Repo
    try {
        $Actual = (git rev-parse HEAD).Trim()
    } finally {
        Pop-Location
    }
    $ModelDir = Join-Path $Repo "universal_robots_ur5e"
    $Files = @("ur5e.xml", "scene.xml", "README.md", "LICENSE", "CHANGELOG.md")
    $Hashes = @{}
    foreach ($Name in $Files) {
        $Path = Join-Path $ModelDir $Name
        if (Test-Path $Path) {
            $Hashes[$Name] = (Get-FileHash -Algorithm SHA256 $Path).Hash.ToLowerInvariant()
        }
    }
    $LockData = [ordered]@{
        repository = $RepoUrl
        commit = $Actual
        fetched_utc = (Get-Date).ToUniversalTime().ToString("o")
        model = "universal_robots_ur5e"
        model_files_sha256 = $Hashes
        note = "Captured from the actual first Windows clone; never replace with a floating main reference."
    }
    $LockData | ConvertTo-Json -Depth 8 | Set-Content -Encoding UTF8 $Lock
    Write-Host "Captured exact Menagerie commit: $Actual"
}

$Scene = Join-Path $Repo "universal_robots_ur5e\scene.xml"
if (-not (Test-Path $Scene)) { throw "UR5e scene.xml not found: $Scene" }
Write-Host "UR5e scene ready: $Scene"
