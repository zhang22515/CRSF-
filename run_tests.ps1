$ErrorActionPreference = "Stop"

$ProjectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$Src = Join-Path $ProjectRoot "src"
$env:PYTHONPATH = $Src

python -m unittest discover -s (Join-Path $ProjectRoot "tests") -p "test_*.py" -v
