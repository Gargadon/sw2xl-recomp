# Measures the CPU, GPU and memory use of the running game. It only reads.
# Start the game with run.ps1, reach the scene to compare, then run this script.
# It stops after -Seconds, or earlier when the game closes.
param(
    [ValidateRange(5, 3600)]
    [int]$Seconds = 60,
    [ValidatePattern('^[\w.-]+$')]
    [string]$Label = 'capture',
    [int]$ProcessId = 0,
    [string]$OutputDir = (Join-Path $PSScriptRoot 'out\perf')
)

$ErrorActionPreference = 'Stop'
Add-Type -Namespace Sw2 -Name ThreadInfo -MemberDefinition @'
[DllImport("kernel32.dll")] static extern System.IntPtr OpenThread(uint access, bool inherit, uint id);
[DllImport("kernel32.dll")] static extern bool CloseHandle(System.IntPtr handle);
[DllImport("kernel32.dll")] static extern int GetThreadDescription(System.IntPtr thread, out System.IntPtr text);
[DllImport("kernel32.dll")] static extern System.IntPtr LocalFree(System.IntPtr memory);
public static string GetName(uint id) {
    System.IntPtr thread = OpenThread(0x0800, false, id);
    if (thread == System.IntPtr.Zero) return "";
    System.IntPtr text;
    string name = "";
    if (GetThreadDescription(thread, out text) >= 0) {
        name = System.Runtime.InteropServices.Marshal.PtrToStringUni(text);
        LocalFree(text);
    }
    CloseHandle(thread);
    return name;
}
'@

if ($ProcessId) {
    $game = Get-Process -Id $ProcessId
} else {
    $found = @(Get-Process -Name 'samurai_warriors_2' -ErrorAction SilentlyContinue)
    if ($found.Count -ne 1) { throw "Expected one running game, found $($found.Count). Start it with run.ps1 or pass -ProcessId." }
    $game = $found[0]
}

$names = @{}
function Get-ThreadTimes {
    $times = @{}
    foreach ($thread in $game.Threads) {
        # A thread can end while it is being read.
        try { $times[$thread.Id] = $thread.TotalProcessorTime.TotalSeconds } catch { continue }
        if (!$names[$thread.Id]) { $names[$thread.Id] = [Sw2.ThreadInfo]::GetName($thread.Id) }
    }
    return $times
}

$samples = [Collections.Generic.List[object]]::new()
$game.Refresh()
$firstCpu = $lastCpu = $game.TotalProcessorTime.TotalSeconds
$firstThreads = $lastThreads = Get-ThreadTimes
$lastTime = 0.0
# Keeps the last value of threads that end, such as all of them at exit.
$finalThreads = $firstThreads.Clone()
$clock = [Diagnostics.Stopwatch]::StartNew()
while ($lastTime -lt $Seconds) {
    Start-Sleep -Milliseconds 800
    # The CIM class keeps its English names on every Windows language.
    $engines = @(Get-CimInstance Win32_PerfFormattedData_GPUPerformanceCounters_GPUEngine -Filter "Name LIKE 'pid[_]$($game.Id)[_]%engtype[_]3D%'")
    try {
        $game.Refresh()
        if ($game.HasExited) { break }
        $cpu = $game.TotalProcessorTime.TotalSeconds
        $now = $clock.Elapsed.TotalSeconds
        $threadTimes = Get-ThreadTimes
        $private = $game.PrivateMemorySize64 / 1MB
        $working = $game.WorkingSet64 / 1MB
    } catch { break }
    if (!$threadTimes.Count) { break }
    foreach ($id in $threadTimes.Keys) { $finalThreads[$id] = $threadTimes[$id] }
    $step = $now - $lastTime
    $busiest = @(foreach ($id in $threadTimes.Keys) {
        [pscustomobject]@{ Id = $id; Percent = 100 * ($threadTimes[$id] - [double]$lastThreads[$id]) / $step }
    }) | Sort-Object Percent -Descending | Select-Object -First 3
    $samples.Add([pscustomobject][ordered]@{
        Second = [Math]::Round($now, 1)
        Time = (Get-Date).ToString('HH:mm:ss')
        CpuCorePercent = [Math]::Round(100 * ($cpu - $lastCpu) / $step, 1)
        Gpu3DPercent = [double]($engines | Measure-Object UtilizationPercentage -Sum).Sum
        PrivateMB = [Math]::Round($private)
        WorkingSetMB = [Math]::Round($working)
        BusiestThreads = (@($busiest | ForEach-Object { "{0}={1:0}" -f $(if ($names[$_.Id]) { $names[$_.Id] } else { $_.Id }), $_.Percent }) -join '; ')
    })
    $lastCpu = $cpu; $lastThreads = $threadTimes; $lastTime = $now
}
if (!$samples.Count) { throw 'The game closed before the first sample.' }
$elapsed = $lastTime

$threads = foreach ($id in $finalThreads.Keys) {
    # A thread that started during the measurement counts from zero.
    $used = $finalThreads[$id] - [double]$firstThreads[$id]
    $name = if ($names[$id]) { $names[$id] } else { "thread $id" }
    [pscustomobject]@{ Thread = $name; CorePercent = [Math]::Round(100 * $used / $elapsed, 1) }
}
$threads = @($threads | Sort-Object CorePercent -Descending)

$summary = [pscustomobject][ordered]@{
    Label = $Label
    Time = (Get-Date).ToString('s')
    Seconds = [Math]::Round($elapsed, 1)
    # 100 is one full core.
    CpuCorePercent = [Math]::Round(100 * ($lastCpu - $firstCpu) / $elapsed, 1)
    CpuTotalPercent = [Math]::Round(100 * ($lastCpu - $firstCpu) / $elapsed / [Environment]::ProcessorCount, 1)
    Gpu3DPercent = [Math]::Round(($samples | Measure-Object Gpu3DPercent -Average).Average, 1)
    Gpu3DPeakPercent = [Math]::Round(($samples | Measure-Object Gpu3DPercent -Maximum).Maximum, 1)
    PrivateMB = [Math]::Round(($samples | Measure-Object PrivateMB -Average).Average)
    WorkingSetMB = [Math]::Round(($samples | Measure-Object WorkingSetMB -Average).Average)
}
New-Item -ItemType Directory -Path $OutputDir -Force | Out-Null
$base = Join-Path $OutputDir ("{0}-{1}" -f $Label, (Get-Date -Format 'yyyyMMdd-HHmmss-fff'))
$summary | Export-Csv -LiteralPath "$base.csv" -NoTypeInformation -Encoding UTF8
$samples | Export-Csv -LiteralPath "$base-samples.csv" -NoTypeInformation -Encoding UTF8
$threads | Export-Csv -LiteralPath "$base-threads.csv" -NoTypeInformation -Encoding UTF8
$summary | Format-List | Out-String | Write-Host
$threads | Where-Object CorePercent -ge 0.5 | Format-Table -AutoSize | Out-String | Write-Host
Write-Host "Saved: $base.csv"
