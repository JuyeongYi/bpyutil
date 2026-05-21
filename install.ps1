# bpyutil 설치 스크립트 (Windows PowerShell)
#
# 1) uv 설치 여부 확인 → 없으면 설치
# 2) Python 3.13 보장
# 3) 현재 디렉토리(또는 -RepoUrl 지정 시 GitHub 저장소)에서 uv tool install
#
# 사용:
#   .\install.ps1                                     # 로컬 체크아웃에서 설치
#   .\install.ps1 -RepoUrl https://github.com/owner/bpyutil  # 원격 git에서 설치
#   .\install.ps1 -Force                              # 이미 설치된 경우에도 reinstall

[CmdletBinding()]
param(
    [string]$RepoUrl = "",
    [switch]$Force
)

$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"  # Invoke-WebRequest 가속

function Write-Step($msg) {
    Write-Host ""
    Write-Host "==> $msg" -ForegroundColor Cyan
}

function Test-Command($name) {
    return [bool](Get-Command $name -ErrorAction SilentlyContinue)
}

# 1) uv 설치
Write-Step "uv 확인"
if (Test-Command uv) {
    $uvVersion = (uv --version) 2>$null
    Write-Host "이미 설치됨: $uvVersion"
} else {
    Write-Host "uv 미설치 — Astral 공식 설치 스크립트 실행"
    Invoke-RestMethod https://astral.sh/uv/install.ps1 | Invoke-Expression

    # 새 세션 PATH 즉시 반영
    $env:Path = [Environment]::GetEnvironmentVariable("Path", "User") + ";" + `
                [Environment]::GetEnvironmentVariable("Path", "Machine")

    if (-not (Test-Command uv)) {
        Write-Error "uv 설치 실패 — PowerShell을 재시작하고 다시 시도하세요."
        exit 1
    }
    Write-Host "uv 설치 완료: $(uv --version)"
}

# 2) Python 3.13
Write-Step "Python 3.13 확인 / 설치"
uv python install 3.13

# 3) bpyutil 설치
Write-Step "bpyutil 설치"
$installArgs = @("tool", "install", "--python", "3.13")
if ($Force) { $installArgs += "--reinstall" }

if ($RepoUrl) {
    $installArgs += "git+$RepoUrl"
    Write-Host "원격 설치: $RepoUrl"
} else {
    $scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
    $installArgs += $scriptDir
    Write-Host "로컬 설치: $scriptDir"
}

& uv @installArgs
if ($LASTEXITCODE -ne 0) {
    Write-Error "bpyutil 설치 실패 (exit $LASTEXITCODE)"
    exit $LASTEXITCODE
}

# 4) 검증
Write-Step "설치 검증"
if (Test-Command bpyutil) {
    Write-Host "OK — 'bpyutil' 명령 사용 가능"
    Write-Host ""
    Write-Host "다음 단계:"
    Write-Host "  bpyutil               # GUI"
    Write-Host "  bpyutil --help        # CLI 도움말"
} else {
    Write-Warning "PATH에 bpyutil이 보이지 않습니다. 새 PowerShell 세션에서 다시 시도하세요."
}
