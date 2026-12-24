# Builds a separate Release copy with per frame counters, to find frame drops.
# It never replaces the normal build. Run build.ps1 once before this script.
param(
    [ValidateRange(1, 256)]
    [int]$Jobs = 6
)

$ErrorActionPreference = 'Stop'
$sdkRoot = Split-Path -Parent $PSScriptRoot
$vsRoot = 'C:\Program Files\Microsoft Visual Studio\18\Community'
& "$vsRoot\Common7\Tools\Launch-VsDevShell.ps1" -Arch amd64 -HostArch amd64 -SkipAutomaticLocation
$env:PATH = "$vsRoot\VC\Tools\Llvm\x64\bin;" + $env:PATH
$buildDir = Join-Path $PSScriptRoot 'out\build\win-amd64-perf'
Push-Location $PSScriptRoot
try {
    cmake --preset win-amd64-release -B $buildDir "-DREXSDK_DIR=$sdkRoot" -DSW2_PREPARE_GAME=OFF -DSW2_PERF_COUNTERS=ON
    if ($LASTEXITCODE -ne 0) { throw 'Configuration failed.' }
    cmake --build $buildDir -j $Jobs
    if ($LASTEXITCODE -ne 0) { throw 'Build failed.' }
} finally {
    Pop-Location
}
Write-Host "Instrumented build ready: $buildDir"
