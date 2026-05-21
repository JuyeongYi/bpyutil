# bpyutil 실행 스크립트 (Windows PowerShell)
#
# PATH에 bpyutil이 있으면 그대로 실행, 없으면 uv tool run으로 폴백.
#
# 사용:
#   .\run.ps1                    # GUI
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

# bpyutil이 PATH에 없으면 uv tool로 실행 시도
if (Test-Command uv) {
    Write-Host "bpyutil이 PATH에 없어 'uv tool run'으로 실행합니다." -ForegroundColor Yellow
    & uv tool run --python 3.13 bpyutil @args
    exit $LASTEXITCODE
}

Write-Error "bpyutil도 uv도 찾을 수 없습니다. 먼저 .\install.ps1 을 실행하세요."
exit 1
