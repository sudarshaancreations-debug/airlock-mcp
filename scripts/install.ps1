# Airlock Windows 10/11 Setup Script
param(
    [string]$ArchivePath = "",
    [string]$ExpectedSha256 = ""
)

$ErrorActionPreference = "Stop"

Write-Host "Checking Python 3.11+ and Node.js 18+..."
$pyVer = python -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')"
if ([version]$pyVer -lt [version]"3.11") {
    throw "Python 3.11+ is required (found $pyVer)."
}
node --version | Out-Null

if ($ArchivePath -and $ExpectedSha256) {
    $actual = (Get-FileHash -Path $ArchivePath -Algorithm SHA256).Hash.ToLowerInvariant()
    if ($actual -ne $ExpectedSha256.ToLowerInvariant()) {
        throw "SHA-256 mismatch for $ArchivePath (expected $ExpectedSha256, got $actual)."
    }
    Write-Host "Verified SHA-256 checksum for $ArchivePath."
}

if (-not (Test-Path ".venv")) {
    python -m venv .venv
}

.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\pip.exe install -e ".[windows,dev]"

Push-Location frontend
npm ci
npm run build
Pop-Location

if (-not (Test-Path ".env") -and (Test-Path ".env.example")) {
    Copy-Item ".env.example" ".env"
}

Write-Host "Airlock Windows setup complete. Run: .\.venv\Scripts\airlock.exe dev --demo"
