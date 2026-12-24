$ErrorActionPreference = 'Stop'
$profileDir = Join-Path $PSScriptRoot 'pgo\raw'

. (Join-Path $PSScriptRoot 'build-env.ps1')
New-Item -ItemType Directory -Path $profileDir -Force | Out-Null
Get-ChildItem -LiteralPath $profileDir -Filter '*.profraw' -File -ErrorAction SilentlyContinue |
    Remove-Item -Force

Push-Location $PSScriptRoot
try {
    cmake --preset win-amd64-release "-DREXSDK_DIR=$sdkRoot" -DSW2_PGO=GENERATE -DSW2_PREPARE_GAME=ON
    if ($LASTEXITCODE -ne 0) { throw 'PGO instrumentation configuration failed.' }
    cmake --build --preset win-amd64-release --target samurai_warriors_2_codegen -j 6
    if ($LASTEXITCODE -ne 0) { throw 'Code generation failed.' }
    cmake --preset win-amd64-release
    if ($LASTEXITCODE -ne 0) { throw 'CMake configuration after codegen failed.' }
    cmake --build --preset win-amd64-release -j 6
    if ($LASTEXITCODE -ne 0) { throw 'PGO instrumentation build failed.' }
} finally {
    Pop-Location
}
Write-Host 'Instrumented build ready. Train it with .\run-pgo-training.ps1'
