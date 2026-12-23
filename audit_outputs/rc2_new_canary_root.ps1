# RC2 clean canary state: ARCHIVE (never delete) the failed-run data root, create a NEW empty root with the
# same operator+SYSTEM ACL, and prove it is empty and that the answer key is outside it.
# Never prints file contents. Writes audit_outputs/NEXUS_RC2_CANARY_DATA_ROOT_PROOF.json.
param(
    [string]$Dev = (Split-Path -Parent $PSScriptRoot),
    [string]$OldRoot = (Join-Path $env:LOCALAPPDATA 'NEXUS\canary\data'),
    [string]$NewRoot = (Join-Path $env:LOCALAPPDATA 'NEXUS\canary\data_rc2'),
    [string]$ArchiveBase = (Join-Path $env:LOCALAPPDATA 'NEXUS\canary\archive')
)
$ErrorActionPreference = 'Stop'
$stamp = Get-Date -Format 'yyyyMMdd_HHmmss'
$proof = [ordered]@{ utc = (Get-Date).ToUniversalTime().ToString('o'); steps = @() }

# --- 1. archive the failed-run root (move on the same volume; nothing is deleted) -----------------
$archived = $null
if (Test-Path -LiteralPath $OldRoot) {
    $before = Get-ChildItem -LiteralPath $OldRoot -Recurse -Force -File -ErrorAction SilentlyContinue
    $dest = Join-Path $ArchiveBase "rc1_failed_canary_$stamp"
    New-Item -ItemType Directory -Force -Path $dest | Out-Null
    Move-Item -LiteralPath $OldRoot -Destination (Join-Path $dest 'data')
    $after = Get-ChildItem -LiteralPath (Join-Path $dest 'data') -Recurse -Force -File -ErrorAction SilentlyContinue
    $archived = [ordered]@{
        archive_path = $dest; files_before = @($before).Count; files_after_move = @($after).Count
        bytes_after_move = [int64](($after | Measure-Object Length -Sum).Sum)
        old_root_exists_after = (Test-Path -LiteralPath $OldRoot)
    }
}
$proof.archived_previous_run = $archived

# --- 2. new empty root via the existing qualification script (same ACL model) ----------------------
& (Join-Path $PSScriptRoot 'qualify_production_storage.ps1') -DataRoot $NewRoot -RepoRoot $Dev | Out-Null

# --- 3. emptiness proof ------------------------------------------------------------------------------
$files = @(Get-ChildItem -LiteralPath $NewRoot -Recurse -Force -File -ErrorAction SilentlyContinue)
$dirs = @(Get-ChildItem -LiteralPath $NewRoot -Recurse -Force -Directory -ErrorAction SilentlyContinue | ForEach-Object { $_.FullName.Substring($NewRoot.Length).TrimStart('\') })
$mustBeEmpty = [ordered]@{
    kb = Join-Path $NewRoot 'kb'; reports = Join-Path $NewRoot 'reports'; bulk_checkpoints = Join-Path $NewRoot 'bulk'
    run_state = Join-Path $NewRoot 'runs'; temporary = Join-Path $NewRoot 'temporary'; logs = Join-Path $NewRoot 'logs'
}
$storeCounts = [ordered]@{}
foreach ($k in $mustBeEmpty.Keys) {
    $storeCounts[$k] = @(Get-ChildItem -LiteralPath $mustBeEmpty[$k] -Recurse -Force -File -ErrorAction SilentlyContinue).Count
}
$kbFile = Join-Path $NewRoot 'kb\hsd_kb.sqlite'
$clean = ($files.Count -eq 0) -and (-not (Test-Path -LiteralPath $kbFile)) -and (($storeCounts.Values | Measure-Object -Sum).Sum -eq 0)
$proof.new_root = $NewRoot
$proof.new_root_total_files = $files.Count
$proof.new_root_directories = $dirs
$proof.store_file_counts = $storeCounts
$proof.retrieval_cache = 'in-memory only (no disk path); empty at process start'
$proof.CANARY_DATA_ROOT_CLEAN = if ($clean) { 'PASS' } else { 'FAIL' }

# --- 4. ACL ---------------------------------------------------------------------------------------------
$me = [System.Security.Principal.WindowsIdentity]::GetCurrent().Name
$acl = Get-Acl -LiteralPath $NewRoot
$proof.acl = @($acl.Access | ForEach-Object { '{0}:{1}' -f $_.IdentityReference.Value, $_.FileSystemRights })
$proof.acl_inheritance_removed = $acl.AreAccessRulesProtected

# --- 5. answer-key isolation --------------------------------------------------------------------------------
$answerKey = Join-Path $Dev 'golden_cases'
$rcGolden = Join-Path $env:LOCALAPPDATA 'NEXUS\rc\nexus-canary-rc2\golden_cases'
$normRoot = ([IO.Path]::GetFullPath($NewRoot)).TrimEnd('\') + '\'
function Inside([string]$p) { return ([IO.Path]::GetFullPath($p)).TrimEnd('\') + '\' -like ($normRoot + '*') }
$leaked = @(Get-ChildItem -LiteralPath $NewRoot -Recurse -Force -File -ErrorAction SilentlyContinue | Where-Object { $_.FullName -match 'golden|expected_|answer' })
$proof.answer_key = [ordered]@{
    dev_answer_key_path = $answerKey; dev_answer_key_inside_data_root = (Inside $answerKey)
    rc_answer_key_path = $rcGolden; rc_answer_key_inside_data_root = (Inside $rcGolden)
    answer_key_like_files_in_data_root = $leaked.Count
    note = 'NEXUS_VALIDATION_DATA_DIR must point at the answer key OUTSIDE the data root; config.validate_data_isolation enforces VALIDATION_DATA_MUST_BE_SEPARATE at startup.'
}
$proof.ANSWER_KEY_EXPOSURE_CHECK = if ((-not (Inside $answerKey)) -and (-not (Inside $rcGolden)) -and $leaked.Count -eq 0) { 'PASS' } else { 'FAIL' }

$out = Join-Path $Dev 'audit_outputs\NEXUS_RC2_CANARY_DATA_ROOT_PROOF.json'
$proof | ConvertTo-Json -Depth 6 | Set-Content -LiteralPath $out -Encoding UTF8
"CANARY_DATA_ROOT_CLEAN=$($proof.CANARY_DATA_ROOT_CLEAN)  ANSWER_KEY_EXPOSURE_CHECK=$($proof.ANSWER_KEY_EXPOSURE_CHECK)"
"archived: " + ($archived | ConvertTo-Json -Compress)
"new root files: $($files.Count); dirs: $($dirs -join ', ')"
