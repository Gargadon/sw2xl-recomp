# Sets $sdkRoot and the Visual Studio environment. The build scripts load it.
# The SDK is the parent folder when its version is the one of the manifest, or
# .\rexglue-sdk, which launcher.cmd downloads.
# Keep these rules in step with build-env.sh and launcher\Installer.cs.
$sdkWanted = (Select-String -LiteralPath (Join-Path $PSScriptRoot 'samurai_warriors_2_manifest.toml') -Pattern '^sdk_version\s*=\s*"([\d.]+)"').Matches[0].Groups[1].Value
function Test-Sdk([string]$path) {
    $project = Join-Path $path 'CMakeLists.txt'
    if (!(Test-Path -LiteralPath $project) -or !(Test-Path -LiteralPath (Join-Path $path 'include\rex'))) { return $false }
    $mark = Join-Path $path '.sw2-version'
    if (Test-Path -LiteralPath $mark) { return (Get-Content -LiteralPath $mark -TotalCount 1).Trim() -eq "v$sdkWanted" }
    # v0.16.1 calls itself 0.16.0, so the last number is not compared.
    $found = Select-String -LiteralPath $project -Pattern '^ *VERSION (\d+\.\d+)' | Select-Object -First 1
    return $found -and $found.Matches[0].Groups[1].Value -eq ($sdkWanted -replace '\.\d+$')
}
$sdkRoot = Split-Path -Parent $PSScriptRoot
if (!(Test-Sdk $sdkRoot)) {
    $sdkRoot = Join-Path $PSScriptRoot 'rexglue-sdk'
    if (!(Test-Sdk $sdkRoot)) { throw "ReXGlue SDK $sdkWanted not found. Run launcher.cmd to download it." }
}
$vswhere = Join-Path ${env:ProgramFiles(x86)} 'Microsoft Visual Studio\Installer\vswhere.exe'
$vsRoot = if (Test-Path -LiteralPath $vswhere) {
    & $vswhere -products * -version '[18.0,' -latest -property installationPath -requires Microsoft.VisualStudio.Component.VC.Llvm.Clang
}
if (!$vsRoot) { $vsRoot = 'C:\Program Files\Microsoft Visual Studio\18\Community' }
if (!(Test-Path -LiteralPath "$vsRoot\VC\Tools\Llvm\x64\bin\clang.exe")) {
    throw 'Visual Studio 2026 with the C++ Clang tools was not found.'
}
& "$vsRoot\Common7\Tools\Launch-VsDevShell.ps1" -Arch amd64 -HostArch amd64 -SkipAutomaticLocation
$env:PATH = "$vsRoot\VC\Tools\Llvm\x64\bin;" + $env:PATH
