param(
    [string]$OutputDir = (Join-Path $PSScriptRoot 'dist\sw2xl-test-bundle'),
    [switch]$SkipGameData,
    [switch]$SkipUserData,
    [switch]$Zip,
    [switch]$Force
)

$ErrorActionPreference = 'Stop'
$sdkRoot = Split-Path -Parent $PSScriptRoot
$buildDir = Join-Path $PSScriptRoot 'out\build\win-amd64-release'
$gameDir = Join-Path $sdkRoot 'Samurai Warriors 2 (USA, Europe)'
$output = [IO.Path]::GetFullPath($OutputDir)
$required = @('samurai_warriors_2.exe', 'samurai_warriors_2_SW2XL_US.dll', 'rexkernel.dll', 'rexgpu-xenos-d3d12.dll', 'SDL3.dll')

foreach ($file in $required) {
    if (!(Test-Path -LiteralPath (Join-Path $buildDir $file))) {
        throw "Missing $file. Run .\build.ps1 first."
    }
}
if (Test-Path -LiteralPath $output) {
    if (!$Force) { throw "Output already exists: $output (use -Force to replace it)." }
    Remove-Item -LiteralPath $output -Recurse -Force
}
New-Item -ItemType Directory -Path $output | Out-Null
# The SDK loads its modules at run time, so every staged DLL belongs in the bundle.
Copy-Item -LiteralPath (Join-Path $buildDir 'samurai_warriors_2.exe') -Destination $output
Get-ChildItem -LiteralPath $buildDir -Filter '*.dll' -File | Copy-Item -Destination $output

if (!$SkipGameData) {
    if (!(Test-Path -LiteralPath $gameDir)) { throw "Game data was not found at $gameDir." }
    Copy-Item -LiteralPath $gameDir -Destination (Join-Path $output 'game') -Recurse
}
if (!$SkipUserData) {
    $userData = Join-Path $PSScriptRoot 'userdata'
    if (Test-Path -LiteralPath $userData) {
        Copy-Item -LiteralPath $userData -Destination (Join-Path $output 'userdata') -Recurse
    }
}
New-Item -ItemType Directory -Path (Join-Path $output 'cache') -Force | Out-Null

$launcher = @'
$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot
$exe = Join-Path $root 'samurai_warriors_2.exe'
$game = Join-Path $root 'game'
if (!(Test-Path -LiteralPath (Join-Path $game 'default.xex'))) {
    throw 'Game data is missing from the bundle\game directory.'
}
$launchArgs = @($args)
# True when the user already gave a setting, by its current or its pre-0.15 name.
function Test-LaunchOption([string[]]$Names) {
    foreach ($name in $Names) {
        if ($launchArgs | Where-Object { $_ -eq "--$name" -or $_ -like "--$name=*" -or $_ -eq "--no-$name" }) { return $true }
    }
    return $false
}
if (!(Test-LaunchOption 'ui.fullscreen', 'fullscreen')) { $launchArgs += '--no-ui.fullscreen' }
if (!(Test-LaunchOption 'hid.mnk_mode', 'mnk_mode')) { $launchArgs += '--hid.mnk_mode' }
$defaults = @(
    @('hid.drivers', 'xinput'),
    @('log.level', 'warn', 'log_level'),
    @('gpu.d3d12.render_target_path', 'rtv'),
    @('app.user_root', (Join-Path $root 'userdata'), 'user_data_root'),
    @('app.cache_root', (Join-Path $root 'cache'), 'cache_root')
)
foreach ($default in $defaults) {
    $names = @($default[0]) + @($default | Select-Object -Skip 2)
    if (!(Test-LaunchOption $names)) { $launchArgs += "--$($default[0])=$($default[1])" }
}
Push-Location $root
try {
    & $exe "--title.game_root=$game" @launchArgs
} finally {
    Pop-Location
}
'@
[IO.File]::WriteAllText((Join-Path $output 'run.ps1'), $launcher, [Text.UTF8Encoding]::new($false))

$notes = @'
# Samurai Warriors 2: Xtreme Legends test bundle

Run `run.ps1` from PowerShell. Runtime data, DLC, saves, shader cache, and logs
remain inside this directory. The bundle contains local game data and is meant
for private testing.
'@
[IO.File]::WriteAllText((Join-Path $output 'README.md'), $notes, [Text.UTF8Encoding]::new($false))

if ($Zip) {
    $zipPath = "$output.zip"
    if (Test-Path -LiteralPath $zipPath) {
        if (!$Force) { throw "Archive already exists: $zipPath (use -Force to replace it)." }
        Remove-Item -LiteralPath $zipPath -Force
    }
    Compress-Archive -LiteralPath $output -DestinationPath $zipPath -CompressionLevel Fastest
    Write-Host "Created archive: $zipPath"
}
Write-Host "Created portable test bundle: $output"
