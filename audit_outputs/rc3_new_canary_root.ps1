# RC3 clean canary state: ARCHIVE (never delete) the RC2 failed-canary data + checkpoint under an audit-only
# folder marked RC2_FAILED_CANARY, create a NEW empty operator+SYSTEM-only root, and prove it is empty and that the
# answer key is outside it. Never prints file contents. Writes audit_outputs/NEXUS_RC3_CANARY_DATA_ROOT_PROOF.json.
param(
    [string]$Dev = (Split-Path -Parent $PSScriptRoot),
    [string]$OldRoot = (Join-Path $env:LOCALAPPDATA 'NEXUS\canary\data_rc2'),
    [string]$NewRoot = (Join-Path $env:LOCALAPPDATA 'NEXUS\canary\data_rc3'),
    [string]$ArchiveBase = (Join-Path $env:LOCALAPPDATA 'NEXUS\canary\archive')
)
$ErrorActionPreference = 'Stop'
$stamp = Get-Date -Format 'yyyyMMdd_HHmmss'
$proof = [ordered]@{ utc = (Get-Date).ToUniversalTime().ToString('o'); steps = @() }

$dest = Join-Path $ArchiveBase "RC2_FAILED_CANARY_$stamp"
New-Item -ItemType Directory -Force -Path $dest | Out-Null
Set-Content -LiteralPath (Join-Path $dest 'RC2_FAILED_CANARY.marker.txt') -Encoding ASCII -Value @(
    'RC2_FAILED_CANARY - AUDIT ONLY',
    'Stopped on HSD 16031736237 (credential-shaped content in unredacted target.raw / attachment content).',
    'Contains HSD ticket text and attachment content. Do NOT use as an operational KB/cache/run root. Do NOT delete without approval.')
$archived = [ordered]@{ archive_path = $dest }
if (Test-Path -LiteralPath $OldRoot) {
    $n = @(Get-ChildItem -LiteralPath $OldRoot -Recurse -Force -File -ErrorAction SilentlyContinue).Count
    Move-Item -LiteralPath $OldRoot -Destination (Join-Path $dest 'data')
    $archived.data_files = $n
    $archived.old_root_exists_after = (Test-Path -LiteralPath $OldRoot)
}
$cp = Join-Path $Dev 'audit_outputs\NEXUS_RC2_CANARY_CHECKPOINT.json'
if (Test-Path -LiteralPath $cp) { Move-Item -LiteralPath $cp -Destination (Join-Path $dest 'checkpoint_NEXUS_RC2_CANARY_CHECKPOINT.json'); $archived.checkpoint_archived = $true }
$probe = Join-Path $Dev 'audit_outputs\NEXUS_RC2_LIVE_READ_PROBE.json'
if (Test-Path -LiteralPath $probe) { Copy-Item -LiteralPath $probe -Destination (Join-Path $dest 'NEXUS_RC2_LIVE_READ_PROBE.json') }
$proof.archived_rc2_canary = $archived

& (Join-Path $PSScriptRoot 'qualify_production_storage.ps1') -DataRoot $NewRoot -RepoRoot $Dev | Out-Null

$files = @(Get-ChildItem -LiteralPath $NewRoot -Recurse -Force -File -ErrorAction SilentlyContinue)
$dirs = @(Get-ChildItem -LiteralPath $NewRoot -Recurse -Force -Directory -ErrorAction SilentlyContinue | ForEach-Object { $_.FullName.Substring($NewRoot.Length).TrimStart('\') })
$stores = [ordered]@{ reports = 'reports'; operational_kb = 'kb'; bulk_checkpoints = 'bulk'; run_artifacts = 'runs'; temporary = 'temporary'; logs = 'logs' }
$counts = [ordered]@{}
foreach ($k in $stores.Keys) { $counts[$k] = @(Get-ChildItem -LiteralPath (Join-Path $NewRoot $stores[$k]) -Recurse -Force -File -ErrorAction SilentlyContinue).Count }
$kbFile = Join-Path $NewRoot 'kb\hsd_kb.sqlite'
$clean = ($files.Count -eq 0) -and (-not (Test-Path -LiteralPath $kbFile)) -and (($counts.Values | Measure-Object -Sum).Sum -eq 0)
$proof.new_root = $NewRoot
$proof.new_root_total_files = $files.Count
$proof.new_root_directories = $dirs
$proof.store_file_counts = $counts
$proof.operational_kb_entries = 0
$proof.retrieval_cache = 'in-memory only (no disk path); 0 at process start'
$proof.CANARY_DATA_ROOT_CLEAN = if ($clean) { 'PASS' } else { 'FAIL' }
$acl = Get-Acl -LiteralPath $NewRoot
$proof.acl = @($acl.Access | ForEach-Object { '{0}:{1}' -f $_.IdentityReference.Value, $_.FileSystemRights })
$proof.acl_inheritance_removed = $acl.AreAccessRulesProtected

$answerKey = Join-Path $Dev 'golden_cases'
$rcGolden = Join-Path $env:LOCALAPPDATA 'NEXUS\rc\nexus-canary-rc3\golden_cases'
$normRoot = ([IO.Path]::GetFullPath($NewRoot)).TrimEnd('\') + '\'
function Inside([string]$p) { return ([IO.Path]::GetFullPath($p)).TrimEnd('\') + '\' -like ($normRoot + '*') }
$leaked = @(Get-ChildItem -LiteralPath $NewRoot -Recurse -Force -File -ErrorAction SilentlyContinue | Where-Object { $_.FullName -match 'golden|expected_|answer' })
$proof.answer_key = [ordered]@{ dev_answer_key_inside_data_root = (Inside $answerKey); rc_answer_key_inside_data_root = (Inside $rcGolden); answer_key_like_files_in_data_root = $leaked.Count }
$proof.ANSWER_KEY_EXPOSURE_CHECK = if ((-not (Inside $answerKey)) -and (-not (Inside $rcGolden)) -and $leaked.Count -eq 0) { 'PASS' } else { 'FAIL' }
$proof | ConvertTo-Json -Depth 6 | Set-Content -LiteralPath (Join-Path $Dev 'audit_outputs\NEXUS_RC3_CANARY_DATA_ROOT_PROOF.json') -Encoding UTF8
"CANARY_DATA_ROOT_CLEAN=$($proof.CANARY_DATA_ROOT_CLEAN)  ANSWER_KEY_EXPOSURE_CHECK=$($proof.ANSWER_KEY_EXPOSURE_CHECK)"
"archived: " + ($archived | ConvertTo-Json -Compress)
"new root files: $($files.Count); dirs: $($dirs -join ', ')"
