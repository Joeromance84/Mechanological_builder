# fix_pyproject_and_install.ps1
# This script clears potential BOM/errors from pyproject.toml, sets environment, installs package, and runs tests.

$projectRoot = Get-Location
Write-Host "Running fix and verify script in $projectRoot" -ForegroundColor Cyan

# 1) Check first 10 bytes of pyproject.toml to detect BOM
Write-Host "Checking first 10 bytes of pyproject.toml for BOM..." -ForegroundColor Yellow
$bytes = Get-Content -Path .\pyproject.toml -Encoding Byte -TotalCount 10
Write-Host "First 10 bytes:" ([string]::Join(' ', $bytes)) -ForegroundColor Green

# 2) Remove and recreate pyproject.toml if BOM detected or on user confirmation
if ($bytes[0] -eq 239 -and $bytes[1] -eq 187 -and $bytes[2] -eq 191) {
    Write-Host "UTF-8 BOM detected in pyproject.toml. Recreating file..." -ForegroundColor Red
    Remove-Item -Path .\pyproject.toml -Force -ErrorAction SilentlyContinue

    $pyprojectContent = @"
[project]
name = "mechanological_builder"
version = "0.1.0"
dependencies = [
    "pytest>=8.4.2",
    "pytest-asyncio>=1.2.0",
    "pytest-insta>=0.3.0",
    "pytest-cov>=7.0.0"
]

[tool.pytest.ini_options]
asyncio_mode = "auto"
python_files = ["test_*.py"]
python_functions = ["test_*"]
addopts = "--cov=mb.engines --cov-report=term-missing --cov-report=html"
"@
    [System.IO.File]::WriteAllText("$PWD\pyproject.toml", $pyprojectContent, [System.Text.Encoding]::UTF8)
    Write-Host "Recreated pyproject.toml with UTF-8 encoding without BOM." -ForegroundColor Green
} else {
    Write-Host "No BOM detected. Proceeding without recreating pyproject.toml." -ForegroundColor Green
}

# 3) Verify file bytes after potential rewrite
$bytesAfter = Get-Content -Path .\pyproject.toml -Encoding Byte -TotalCount 10
Write-Host "First 10 bytes after fix:" ([string]::Join(' ', $bytesAfter)) -ForegroundColor Green

# 4) Set PYTHONPATH environment variable for project packages
$mbPath = Join-Path $projectRoot "mb"
$enginesPath = Join-Path $mbPath "engines"
$env:PYTHONPATH = "$mbPath;$enginesPath"
Write-Host "Set PYTHONPATH to: $env:PYTHONPATH" -ForegroundColor Green

# 5) Install package in editable mode using pip
Write-Host "Installing package in editable mode..." -ForegroundColor Yellow
pip install -e . | Tee-Object -Variable pipOutput

if ($LASTEXITCODE -ne 0) {
    Write-Host "pip install failed. Output:" -ForegroundColor Red
    $pipOutput | ForEach-Object { Write-Host $_ }
    exit 1
} else {
    Write-Host "Package installed successfully." -ForegroundColor Green
}

# 6) Run tests with coverage and snapshot verification
Write-Host "Running pytest with coverage and snapshot checks..." -ForegroundColor Yellow
pytest --cache-clear -v --insta --cov=mb.engines --cov-report=term-missing --cov-report=html tests/ | Tee-Object -Variable testOutput

if ($LASTEXITCODE -ne 0) {
    Write-Host "pytest failed. Output:" -ForegroundColor Red
    $testOutput | ForEach-Object { Write-Host $_ }
    exit 1
} else {
    Write-Host "pytest completed successfully." -ForegroundColor Green
}

# 7) List snapshot files created
$snapshotPath = Join-Path $projectRoot "tests\snapshots"
if (Test-Path $snapshotPath) {
    Write-Host "Listing snapshot files in tests\snapshots ..." -ForegroundColor Green
    Get-ChildItem -Path $snapshotPath -Recurse | ForEach-Object { Write-Host $_.FullName }
} else {
    Write-Host "No snapshot directory found at tests\snapshots." -ForegroundColor Yellow
}

Write-Host "All done!" -ForegroundColor Cyan