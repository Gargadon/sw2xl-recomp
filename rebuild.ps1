param(
    [ValidateRange(1, 256)]
    [int]$Jobs = 6
)

$ErrorActionPreference = 'Stop'
$buildDir = Join-Path $PSScriptRoot 'out\build\win-amd64-release'
foreach ($file in @(
    (Join-Path $buildDir 'CMakeCache.txt'),
    (Join-Path $PSScriptRoot 'generated\default\sources.cmake'),
    (Join-Path $PSScriptRoot 'generated\default\dll_targets.cmake'),
    (Join-Path $PSScriptRoot 'generated\sw2xl_us\sources.cmake')
)) {
    if (!(Test-Path -LiteralPath $file -PathType Leaf)) {
        throw "Initial build is missing: $file. Run build.ps1 with the Title Update and DLC paths first."
    }
}

. (Join-Path $PSScriptRoot 'build-env.ps1')
Push-Location $PSScriptRoot
try {
    # Keep the SDK, PGO mode and profile already stored in CMakeCache.txt.
    cmake --preset win-amd64-release -DSW2_PREPARE_GAME=OFF
    if ($LASTEXITCODE -ne 0) { throw 'Rebuild configuration failed.' }
    cmake --build --preset win-amd64-release -j $Jobs
    if ($LASTEXITCODE -ne 0) { throw 'Rebuild failed.' }
} finally {
    Pop-Location
}
