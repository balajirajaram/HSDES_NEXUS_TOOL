param([int]$CaseTimeoutSeconds = 900)
# Second-five rc.3 canary: ONE HSD at a time, hard timeout per case, checkpoint after each, stop at the first non-zero
# exit (harness exit or extra stop-condition check). No retries. Read-only.
$dev = Split-Path -Parent $PSScriptRoot
$ids = '14026837367','14027679314','14016417265','22015416586','14015196045'
$dpy = Join-Path $dev '.venv\Scripts\python.exe'
foreach ($id in $ids) {
    $log = Join-Path $env:TEMP "canary_rc3s5_$id.txt"
    Remove-Item $log -ErrorAction SilentlyContinue
    powershell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $PSScriptRoot 'run_canary_rc3.ps1') -Mode Case -HsdId $id -CaseTimeoutSeconds $CaseTimeoutSeconds -CheckpointName 'NEXUS_RC3_SECOND5_CHECKPOINT.json' *> $log
    $m = Select-String -Path $log -Pattern 'HARNESS_EXIT=(\d+)' | Select-Object -Last 1
    $code = if ($m) { [int]$m.Matches[0].Groups[1].Value } else { -1 }
    "case $id harness_exit=$code"
    if ($code -ne 0) { "CANARY_STOPPED_P0 at $id (harness exit $code)"; break }
    $env:PYTHONPATH = $dev
    & $dpy (Join-Path $PSScriptRoot 'second5_gate_check.py') $id 2>$null
    if ($LASTEXITCODE -ne 0) { "CANARY_STOPPED_P0 at $id (extra stop condition, exit $LASTEXITCODE)"; break }
}
