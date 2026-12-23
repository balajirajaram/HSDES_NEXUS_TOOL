param([string]$Dev, [string]$Label = 'RC3_ATTEMPT1_HARNESS_FALSE_POSITIVE', [string]$Reason = 'Case 2 stop was a harness regex false positive (escaped newline in serialised JSON).')
# Archive (never delete) rc.3 attempt 1 (stopped by a harness false positive) and recreate an empty root.
$ErrorActionPreference = 'Stop'
$root = Join-Path $env:LOCALAPPDATA 'NEXUS\canary\data_rc3'
$base = Join-Path $env:LOCALAPPDATA 'NEXUS\canary\archive'
$dest = Join-Path $base ($Label + '_' + (Get-Date -Format 'yyyyMMdd_HHmmss'))
New-Item -ItemType Directory -Force -Path $dest | Out-Null
Set-Content -LiteralPath (Join-Path $dest 'MARKER.txt') -Encoding ASCII -Value ("RC3 run - AUDIT ONLY. " + $Reason + " Contains HSD ticket text; do not reuse as an operational root.")
$n = @(Get-ChildItem -LiteralPath $root -Recurse -Force -File -ErrorAction SilentlyContinue).Count
Move-Item -LiteralPath $root -Destination (Join-Path $dest 'data')
$cp = Join-Path $Dev 'audit_outputs\NEXUS_RC3_CANARY_CHECKPOINT.json'
if (Test-Path -LiteralPath $cp) { Move-Item -LiteralPath $cp -Destination (Join-Path $dest 'checkpoint.json') }
& (Join-Path $Dev 'audit_outputs\qualify_production_storage.ps1') -DataRoot $root -RepoRoot $Dev | Out-Null
$files = @(Get-ChildItem -LiteralPath $root -Recurse -Force -File -ErrorAction SilentlyContinue).Count
"archived $n files to $dest"
"new data_rc3 files: $files  CANARY_DATA_ROOT_CLEAN=" + $(if ($files -eq 0 -and -not (Test-Path (Join-Path $root 'kb\hsd_kb.sqlite'))) { 'PASS' } else { 'FAIL' })
"answer key inside root: " + (([IO.Path]::GetFullPath((Join-Path $env:LOCALAPPDATA 'NEXUS\rc\nexus-canary-rc3\golden_cases'))).StartsWith([IO.Path]::GetFullPath($root)))
