# Start the current Web frontend and its Python API from any working directory.
param(
    [int]$Port = 8090,
    [int]$ApiPort = 8765,
    [ValidateSet("memory", "json", "sqlite")][string]$Store = "json"
)

$ErrorActionPreference = "Stop"
$python = $null
foreach ($candidate in @($env:CARDDEPTHS_PYTHON, "python", "python3", "py")) {
    if (-not $candidate) { continue }
    $found = Get-Command $candidate -ErrorAction SilentlyContinue
    if ($found) { $python = $found.Source; break }
}
if (-not $python) {
    Write-Error "No Python found on PATH. Install Python 3.12+, or set CARDDEPTHS_PYTHON to its full path."
    exit 1
}

Push-Location $PSScriptRoot
try {
    & $python -m frontend.web_gui --port $Port --api-port $ApiPort --store $Store
    $resultCode = $LASTEXITCODE
} finally {
    Pop-Location
}
exit $resultCode
