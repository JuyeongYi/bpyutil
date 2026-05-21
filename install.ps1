# bpyutil installer for Windows PowerShell.
#
# 1) Install uv if missing.
# 2) Ensure Python 3.13.
# 3) Install bpyutil from the current directory (or -RepoUrl) via uv tool.
#
# Usage:
#   .\install.ps1                                              # local checkout
#   .\install.ps1 -RepoUrl https://github.com/owner/bpyutil    # remote git
#   .\install.ps1 -Force                                       # reinstall

[CmdletBinding()]
param(
    [string]$RepoUrl = "",
    [switch]$Force
)

$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"

function Write-Step($msg) {
    Write-Host ""
    Write-Host "==> $msg" -ForegroundColor Cyan
}

function Test-Command($name) {
    return [bool](Get-Command $name -ErrorAction SilentlyContinue)
}

# 1) uv
Write-Step "Checking uv"
if (Test-Command uv) {
    $uvVersion = (uv --version) 2>$null
    Write-Host "Already installed: $uvVersion"
} else {
    Write-Host "uv not found - installing via official script"
    Invoke-RestMethod https://astral.sh/uv/install.ps1 | Invoke-Expression

    # Refresh PATH for current session
    $env:Path = [Environment]::GetEnvironmentVariable("Path", "User") + ";" + `
                [Environment]::GetEnvironmentVariable("Path", "Machine")

    if (-not (Test-Command uv)) {
        Write-Error "uv install failed - please restart PowerShell and retry."
        exit 1
    }
    Write-Host "uv installed: $(uv --version)"
}

# 2) Python 3.13
Write-Step "Ensuring Python 3.13"
uv python install 3.13

# 3) bpyutil
Write-Step "Installing bpyutil"
$installArgs = @("tool", "install", "--python", "3.13")
if ($Force) { $installArgs += "--reinstall" }

if ($RepoUrl) {
    $installArgs += "git+$RepoUrl"
    Write-Host "Source: $RepoUrl"
} else {
    $scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
    $installArgs += $scriptDir
    Write-Host "Source: $scriptDir"
}

& uv @installArgs
if ($LASTEXITCODE -ne 0) {
    Write-Error "bpyutil install failed (exit $LASTEXITCODE)"
    exit $LASTEXITCODE
}

# 4) Verify
Write-Step "Verifying install"
if (Test-Command bpyutil) {
    Write-Host "OK - 'bpyutil' command is available."
    Write-Host ""
    Write-Host "Next:"
    Write-Host "  bpyutil               # GUI"
    Write-Host "  bpyutil --help        # CLI help"
} else {
    Write-Warning "bpyutil not visible on PATH yet. Restart PowerShell and retry."
}
