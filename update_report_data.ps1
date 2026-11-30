$ErrorActionPreference = "Stop"

$projectRoot = Split-Path -Parent $PSScriptRoot
if (-not (Test-Path (Join-Path $projectRoot "export_report_data.py"))) {
    $projectRoot = $PSScriptRoot
}

$python = Join-Path $projectRoot ".venv\Scripts\python.exe"
$exportScript = Join-Path $projectRoot "export_report_data.py"
$dataPath = Join-Path $projectRoot "site\report_data.json"

if (-not (Test-Path $python)) {
    throw "Project virtual environment not found at $python"
}

Push-Location $projectRoot
try {
    & $python $exportScript
    if ($LASTEXITCODE -ne 0) {
        throw "Derived data export failed with exit code $LASTEXITCODE"
    }
}
finally {
    Pop-Location
}

if (-not (Test-Path $dataPath)) {
    throw "Derived report data was not created at $dataPath"
}

Write-Host "Derived data updated: $dataPath"