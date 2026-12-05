$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $projectRoot
if (-not (Test-Path -LiteralPath '.venv/Scripts/python.exe')) {
    py -3.10 -m venv .venv
    if ($LASTEXITCODE -ne 0) { throw 'Python 3.10 x64 is required' }
}
& .\.venv\Scripts\python.exe -c "import sys,struct; assert sys.version_info[:2] == (3,10) and struct.calcsize('P') == 8, 'Python 3.10 x64 is required'"
if ($LASTEXITCODE -ne 0) { throw 'Python 3.10 x64 is required' }
& .\.venv\Scripts\python.exe -m pip install -r requirements-lock.txt
if ($LASTEXITCODE -ne 0) { throw 'Dependency installation failed' }
& .\.venv\Scripts\python.exe scripts/collect_licenses.py
if ($LASTEXITCODE -ne 0) { throw 'License collection failed' }
& .\.venv\Scripts\python.exe -m PyInstaller --noconfirm --clean Xbox-Save-Transfer.spec
if ($LASTEXITCODE -ne 0) { throw 'Build failed' }
& .\.venv\Scripts\python.exe scripts/package.py
if ($LASTEXITCODE -ne 0) { throw 'Packaging failed' }
