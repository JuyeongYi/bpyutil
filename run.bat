@echo off
REM bpyutil launcher (cmd.exe).
REM Forwards args to bpyutil if on PATH, otherwise to 'uv tool run'.

setlocal

where bpyutil >nul 2>nul
if not errorlevel 1 (
    bpyutil %*
    exit /b %errorlevel%
)

where uv >nul 2>nul
if not errorlevel 1 (
    echo bpyutil not on PATH - running via 'uv tool run'.
    uv tool run --python 3.13 bpyutil %*
    exit /b %errorlevel%
)

echo ERROR: Neither bpyutil nor uv was found. Run install.bat first.
exit /b 1
