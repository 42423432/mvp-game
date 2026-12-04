# Push the current feature branch using Git's configured credential helper.
param([string]$Remote = "origin")

$ErrorActionPreference = "Stop"
Push-Location (Split-Path -Parent $PSScriptRoot)
try {
    $branch = git symbolic-ref --quiet --short HEAD
    if ($LASTEXITCODE -ne 0) { throw "Check out a feature branch before pushing." }
    if ($branch -in @("main", "master")) {
        throw "Push a feature branch and open a pull request for the default branch."
    }
    git push --set-upstream -- $Remote $branch
    $resultCode = $LASTEXITCODE
} finally {
    Pop-Location
}
exit $resultCode
