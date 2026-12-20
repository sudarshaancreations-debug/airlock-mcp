# Build standalone Airlock.exe on Windows 10/11 (unsigned preview)
$ErrorActionPreference = "Stop"

python -m pip install --upgrade pip
pip install -e ".[windows]" pyinstaller

Push-Location frontend
npm ci
npm run build
Pop-Location

pyinstaller windows/airlock.spec --noconfirm --clean
Write-Host "Built dist\Airlock\Airlock.exe (unsigned preview)."
