# Sets $sdkRoot and the Visual Studio environment. The build scripts load it.
# The SDK is the parent folder, or .\rexglue-sdk when launcher.cmd downloaded it.
# Keep these rules in step with launcher\Installer.cs.
$sdkRoot = Split-Path -Parent $PSScriptRoot
if (!(Test-Path -LiteralPath (Join-Path $sdkRoot 'CMakeLists.txt')) -or !(Test-Path -LiteralPath (Join-Path $sdkRoot 'include\rex'))) {
    $sdkRoot = Join-Path $PSScriptRoot 'rexglue-sdk'
    if (!(Test-Path -LiteralPath (Join-Path $sdkRoot 'include\rex'))) {
        throw 'ReXGlue SDK not found. Run launcher.cmd to download it, or place this folder inside the SDK.'
    }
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
