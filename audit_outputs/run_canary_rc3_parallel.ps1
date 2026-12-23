param([string[]]$Ids = @('16031734105','16031736237','16030948515','16031066261','16031670372'), [int]$CaseTimeoutSeconds = 900)
# Runs the rc.3 canary cases CONCURRENTLY (separate processes, per-case checkpoint). On the first non-zero exit the
# remaining cases are stopped. Read-only; same harness and safety checks as the sequential run.
$dev = Split-Path -Parent $PSScriptRoot
$procs = @{}; $logs = @{}
foreach ($id in $Ids) {
    $logs[$id] = Join-Path $env:TEMP "canary_rc3p_$id.txt"
    Remove-Item $logs[$id], "$($logs[$id]).err" -ErrorAction SilentlyContinue
    $procs[$id] = Start-Process -FilePath powershell -PassThru -WindowStyle Hidden -RedirectStandardOutput $logs[$id] -RedirectStandardError "$($logs[$id]).err" `
        -ArgumentList @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', ('"' + (Join-Path $PSScriptRoot 'run_canary_rc3.ps1') + '"'),
                        '-Mode', 'Case', '-HsdId', $id, '-CaseTimeoutSeconds', $CaseTimeoutSeconds, '-CheckpointName', "NEXUS_RC3_CANARY_CHECKPOINT_$id.json")
}
function Get-CaseExit($id) {
    $m = Select-String -Path $logs[$id] -Pattern 'HARNESS_EXIT=(\d+)' -ErrorAction SilentlyContinue | Select-Object -Last 1
    if ($m) { return [int]$m.Matches[0].Groups[1].Value } else { return $null }
}
$exit = @{}; $stopped = $null
while (@($Ids | Where-Object { -not $exit.ContainsKey($_) }).Count -gt 0 -and -not $stopped) {
    Start-Sleep -Seconds 5
    foreach ($id in $Ids) {
        if ($exit.ContainsKey($id)) { continue }
        $code = Get-CaseExit $id
        if ($null -eq $code -and $procs[$id].HasExited) { $code = -1 }
        if ($null -ne $code) {
            $exit[$id] = $code
            if ($code -ne 0 -and -not $stopped) {
                $stopped = $id
                foreach ($o in $Ids) { if (-not $exit.ContainsKey($o)) { Get-CimInstance Win32_Process | Where-Object { $_.ParentProcessId -eq $procs[$o].Id -or $_.ProcessId -eq $procs[$o].Id } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue } } }
            }
        }
    }
}
$merged = $null
foreach ($id in $Ids) {
    $f = Join-Path $dev "audit_outputs\NEXUS_RC3_CANARY_CHECKPOINT_$id.json"
    if (Test-Path $f) {
        $j = Get-Content $f -Raw | ConvertFrom-Json
        if (-not $merged) { $merged = [ordered]@{ build = $j.build; cases = [ordered]@{} } }
        $merged.cases[$id] = $j.cases.$id
    }
}
if ($merged) { $merged | ConvertTo-Json -Depth 20 | Set-Content (Join-Path $dev 'audit_outputs\NEXUS_RC3_CANARY_CHECKPOINT.json') -Encoding UTF8 }
foreach ($id in $Ids) { "case $id exit=" + $(if ($exit.ContainsKey($id)) { $exit[$id] } else { 'KILLED/NOT_COMPLETED' }) }
if ($stopped) { "STOP: first failure at $stopped" }
