$ErrorActionPreference = "Stop"

$projectRoot = Split-Path -Parent $PSScriptRoot
if (-not (Test-Path (Join-Path $projectRoot "build_report.py"))) {
    $projectRoot = $PSScriptRoot
}

$python = Join-Path $projectRoot ".venv\Scripts\python.exe"
$exportScript = Join-Path $projectRoot "export_report_data.py"
$reportScript = Join-Path $projectRoot "build_report.py"
$reportPath = Join-Path $projectRoot "site\index.html"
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
    & $python $reportScript
    if ($LASTEXITCODE -ne 0) {
        throw "Report generation failed with exit code $LASTEXITCODE"
    }
}
finally {
    Pop-Location
}

if (-not (Test-Path $dataPath)) {
    throw "Derived report data was not created at $dataPath"
}

if (-not (Test-Path $reportPath)) {
    throw "Published report was not created at $reportPath"
}

Write-Host "Derived data created: $dataPath"
Write-Host "Published report created: $reportPath"
Write-Host "Review the generated files, then commit and push them."
