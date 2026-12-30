param(
    [Parameter(Mandatory = $true, ParameterSetName = 'Packages')]
    [string]$TitleUpdatePackage,
    [Parameter(Mandatory = $true, ParameterSetName = 'Packages')]
    [string]$DlcRoot,
    # Builds again a game that is already prepared.
    [Parameter(Mandatory = $true, ParameterSetName = 'Prepared')]
    [switch]$Prepared
)

$ErrorActionPreference = 'Stop'
if ($Prepared) {
    $gameOptions = @('-DSW2_PREPARE_GAME=OFF')
} else {
    if (!(Test-Path -LiteralPath $TitleUpdatePackage -PathType Leaf)) {
        throw "Title Update #3 package not found: $TitleUpdatePackage"
    }
    if (!(Test-Path -LiteralPath $DlcRoot -PathType Container)) {
        throw "XL DLC directory not found: $DlcRoot"
    }
    # Resolve relative input paths before changing to the project directory.
    $TitleUpdatePackage = (Resolve-Path -LiteralPath $TitleUpdatePackage).ProviderPath
    $DlcRoot = (Resolve-Path -LiteralPath $DlcRoot).ProviderPath
    $gameOptions = @('-DSW2_PREPARE_GAME=ON', "-DSW2_DLC_ROOT=$DlcRoot", "-DSW2_TU_PACKAGE=$TitleUpdatePackage")
}
. (Join-Path $PSScriptRoot 'build-env.ps1')
Push-Location $PSScriptRoot
try {
    cmake --preset win-amd64-release "-DREXSDK_DIR=$sdkRoot" -DSW2_PGO=AUTO @gameOptions
    if ($LASTEXITCODE -ne 0) { throw 'CMake configuration failed.' }
    # Codegen creates the source lists and XL target on a fresh checkout.
    cmake --build --preset win-amd64-release --target samurai_warriors_2_codegen -j 6
    if ($LASTEXITCODE -ne 0) { throw 'Code generation failed.' }
    cmake --preset win-amd64-release
    if ($LASTEXITCODE -ne 0) { throw 'CMake configuration after codegen failed.' }
    # launcher.cmd shows this as a new step.
    Write-Host 'SW2-STEP compile'
    cmake --build --preset win-amd64-release -j 6
    if ($LASTEXITCODE -ne 0) { throw 'Build failed.' }
    # Normally the preparation has built it already.
    cmake --build --preset win-amd64-release --target sw2_install_dlc -j 6
    if ($LASTEXITCODE -ne 0) { throw 'Build of the DLC installer failed.' }
} finally {
    Pop-Location
}
