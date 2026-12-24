# Runs the instrumented build of build-perf.ps1 and records every frame.
# Usage: .\run-perf.ps1 <label> [game options]. Close the game normally to save.
$ErrorActionPreference = 'Stop'
$label = if ($args.Count) { [string]$args[0] } else { 'frames' }
if ($label -notmatch '^\w[\w.-]*$') { throw 'The first argument is the capture label, such as "baseline".' }
$gameOptions = @($args | Select-Object -Skip 1)
$csv = Join-Path $PSScriptRoot ("out\perf\frames-{0}-{1}.csv" -f $label, (Get-Date -Format 'yyyyMMdd-HHmmss'))
$previous = $env:SW2_BUILD_NAME
$env:SW2_BUILD_NAME = 'win-amd64-perf'
try {
    & (Join-Path $PSScriptRoot 'run.ps1') "--perf.counters_csv=$csv" '--perf.gpu_timing=true' '--log.level=info' @gameOptions
} finally {
    $env:SW2_BUILD_NAME = $previous
}
Write-Host "Saved: $csv"
