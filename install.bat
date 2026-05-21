@echo off
REM bpyutil installer (cmd.exe).
REM Usage:
REM   install.bat                                   - install from this directory
REM   install.bat https://github.com/owner/bpyutil  - install from a git URL
REM   install.bat --reinstall                       - force reinstall
REM   install.bat <repo> --reinstall                - both

setlocal enabledelayedexpansion

set "SOURCE="
set "EXTRA="
:parseargs
if "%~1"=="" goto done_parse
if /i "%~1"=="--reinstall" (
    set "EXTRA=--reinstall"
) else (
    set "SOURCE=%~1"
)
shift
goto parseargs
:done_parse

if "%SOURCE%"=="" set "SOURCE=%~dp0"

echo.
echo ==^> Checking uv
where uv >nul 2>nul
if errorlevel 1 (
    echo uv not found - installing via official script
    powershell -NoProfile -ExecutionPolicy Bypass -Command "irm https://astral.sh/uv/install.ps1 ^| iex"
    if errorlevel 1 (
        echo ERROR: uv install failed.
        exit /b 1
    )

    REM Try the canonical install path uv writes to.
    if exist "%USERPROFILE%\.local\bin\uv.exe" (
        set "PATH=%USERPROFILE%\.local\bin;%PATH%"
    )

    where uv >nul 2>nul
    if errorlevel 1 (
        echo.
        echo uv was installed but is not visible in this session.
        echo Open a NEW Command Prompt and run install.bat again.
        exit /b 1
    )
)

for /f "delims=" %%v in ('uv --version 2^>nul') do set "UVVER=%%v"
echo uv: %UVVER%

echo.
echo ==^> Ensuring Python 3.13
uv python install 3.13
if errorlevel 1 exit /b %errorlevel%

echo.
echo ==^> Installing bpyutil from: %SOURCE%
if /i "%SOURCE:~0,4%"=="http" (
    uv tool install --python 3.13 %EXTRA% "git+%SOURCE%"
) else (
    uv tool install --python 3.13 %EXTRA% "%SOURCE%"
)
if errorlevel 1 exit /b %errorlevel%

echo.
echo ==^> Verifying install
where bpyutil >nul 2>nul
if errorlevel 1 (
    echo bpyutil not on PATH yet. Open a new Command Prompt and try again.
) else (
    echo OK - 'bpyutil' command is available.
    echo.
    echo Next:
    echo   bpyutil               GUI
    echo   bpyutil --help        CLI help
)

endlocal
