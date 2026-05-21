# bpyutil launcher for Windows PowerShell.
#
# If 'bpyutil' is on PATH, run it; otherwise fall back to 'uv tool run'.
#
# Usage:
#   .\run.ps1                              # GUI
#   .\run.ps1 pack_uv_islands -i in.fbx -o out.fbx
#   .\run.ps1 --help

$ErrorActionPreference = "Stop"

function Test-Command($name) {
    return [bool](Get-Command $name -ErrorAction SilentlyContinue)
}

if (Test-Command bpyutil) {
    & bpyutil @args
    exit $LASTEXITCODE
}

if (Test-Command uv) {
    Write-Host "bpyutil not on PATH - running via 'uv tool run'." -ForegroundColor Yellow
    & uv tool run --python 3.13 bpyutil @args
    exit $LASTEXITCODE
}

Write-Error "Neither bpyutil nor uv was found. Run .\install.ps1 first."
exit 1
