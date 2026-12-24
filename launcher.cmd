@echo off
rem Compiles the launcher when needed and opens it. Files can be dropped on it.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0launcher\build.ps1"
if errorlevel 1 (
    pause
    exit /b 1
)
start "" "%~dp0out\launcher\sw2xl-launcher.exe" %*
