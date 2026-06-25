$ErrorActionPreference = "Stop"

$ProjectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$Venv = Join-Path $ProjectRoot ".venv"
$Python = Join-Path $Venv "Scripts\python.exe"
$Src = Join-Path $ProjectRoot "src"
$Entry = Join-Path $Src "elrs_crsf_parser\app.py"
$Dist = Join-Path $ProjectRoot "dist"
$Build = Join-Path $ProjectRoot "build"

if (-not (Test-Path $Venv)) {
    python -m venv $Venv
}

& $Python -m pip install --upgrade pip
& $Python -m pip install -r (Join-Path $ProjectRoot "requirements.txt")

$env:PYTHONPATH = $Src
& $Python -m unittest discover -s (Join-Path $ProjectRoot "tests") -p "test_*.py" -v

& $Python -m PyInstaller `
    --noconfirm `
    --clean `
    --onefile `
    --windowed `
    --name "ELRS_CRSF_Parser" `
    --paths $Src `
    --distpath $Dist `
    --workpath $Build `
    --specpath $Build `
    --hidden-import serial.tools.list_ports `
    --hidden-import serial.tools.list_ports_windows `
    $Entry

Write-Host ""
Write-Host "Build complete:"
Write-Host (Join-Path $Dist "ELRS_CRSF_Parser.exe")
