# One-command dev launch: backend + graphical frontend (Windows PowerShell).
# The interpreter is discovered, never hard-coded, so this works on any machine.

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

$port = 8765
Start-Process -FilePath $python -ArgumentList "-m", "backend.server", "--port", "$port", "--store", "json" -WindowStyle Hidden
Start-Sleep -Seconds 2
& $python -m legacy.gui --api "http://127.0.0.1:$port"
