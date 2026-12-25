# Compiles the launcher with the C# compiler that Windows includes.
# launcher.cmd runs it; it does nothing when the launcher is up to date.
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$output = Join-Path $root 'out\launcher\sw2xl-launcher.exe'
$logo = Join-Path $root 'sw2xl-recomp-logo.png'
$sources = @(Get-ChildItem -LiteralPath $PSScriptRoot -File) + @(Get-Item -LiteralPath $logo)
if (Test-Path -LiteralPath $output) {
    $built = (Get-Item -LiteralPath $output).LastWriteTimeUtc
    if (!($sources | Where-Object { $_.LastWriteTimeUtc -gt $built })) { return }
}
$framework = Join-Path $env:WINDIR 'Microsoft.NET\Framework64\v4.0.30319'
$compiler = Join-Path $framework 'csc.exe'
if (!(Test-Path -LiteralPath $compiler)) { throw '.NET Framework 4 (64-bit) was not found.' }
New-Item -ItemType Directory -Path (Split-Path -Parent $output) -Force | Out-Null
$references = @('WPF\PresentationCore.dll', 'WPF\PresentationFramework.dll', 'WPF\WindowsBase.dll', 'System.Xaml.dll',
    'System.Windows.Forms.dll', 'System.Drawing.dll') | ForEach-Object { "/reference:$(Join-Path $framework $_)" }
& $compiler /nologo /target:winexe /platform:x64 /optimize+ /codepage:65001 "/out:$output" $references `
    "/win32icon:$PSScriptRoot\launcher.ico" "/resource:$PSScriptRoot\launcher.ico,launcher.ico" `
    "/resource:$PSScriptRoot\Window.xaml,Window.xaml" "/resource:$logo,logo.png" `
    @(Get-ChildItem -LiteralPath $PSScriptRoot -Filter '*.cs' -File | ForEach-Object FullName)
if ($LASTEXITCODE -ne 0) { throw 'The launcher could not be compiled. Close it if it is open.' }
