$ErrorActionPreference = 'Stop'
$sdkRoot = Split-Path -Parent $PSScriptRoot
# run-perf.ps1 selects the instrumented build with SW2_BUILD_NAME.
$buildName = if ($env:SW2_BUILD_NAME) { $env:SW2_BUILD_NAME } else { 'win-amd64-release' }
$exe = Join-Path $PSScriptRoot "out\build\$buildName\samurai_warriors_2.exe"
if (!(Test-Path -LiteralPath $exe)) { throw 'Run build.ps1 first.' }
$launchArgs = @($args)
$localUserData = Join-Path $PSScriptRoot 'userdata'
$localCache = Join-Path $PSScriptRoot 'cache'
# True when the user already gave a setting, by its current or its pre-0.15 name.
function Test-LaunchOption([string[]]$Names) {
    foreach ($name in $Names) {
        if ($launchArgs | Where-Object { $_ -eq "--$name" -or $_ -like "--$name=*" -or $_ -eq "--no-$name" }) { return $true }
    }
    return $false
}
if (!(Test-LaunchOption 'ui.fullscreen', 'fullscreen')) { $launchArgs += '--no-ui.fullscreen' }
# ReXGlue's MnK driver is a synthetic Xbox 360 controller. It is merged with
# the physical XInput pad for player one, so either device can be used.
if (!(Test-LaunchOption 'hid.mnk_mode', 'mnk_mode')) { $launchArgs += '--hid.mnk_mode' }
# Explicit command-line options take precedence over these play defaults.
$defaults = @(
    @('hid.drivers', 'xinput'),
    @('log.level', 'warn', 'log_level'),
    @('gpu.d3d12.render_target_path', 'rtv'),
    @('app.user_root', $localUserData, 'user_data_root'),
    @('app.cache_root', $localCache, 'cache_root')
)
foreach ($default in $defaults) {
    $names = @($default[0]) + @($default | Select-Object -Skip 2)
    if (!(Test-LaunchOption $names)) { $launchArgs += "--$($default[0])=$($default[1])" }
}
Push-Location (Split-Path -Parent $exe)
try {
    # The pipe makes PowerShell wait for a windowed program and set its exit code.
    & $exe "--title.game_root=$sdkRoot\Samurai Warriors 2 (USA, Europe)" @launchArgs | Out-Default
    $gameExitCode = $LASTEXITCODE
} finally {
    Pop-Location
}
if ($gameExitCode -ne 0) {
    $logDir = Join-Path (Split-Path -Parent $exe) 'logs'
    $latestLog = Get-ChildItem -LiteralPath $logDir -Filter 'samurai_warriors_2_*.log' -File -ErrorAction SilentlyContinue |
        Sort-Object LastWriteTime -Descending | Select-Object -First 1
    $logPath = if ($latestLog) { $latestLog.FullName } else { $logDir }
    throw "Game exited with code $gameExitCode. See log: $logPath"
}
