# Provisions (idempotently) the NEXUS canary data root outside any sync folder, restricts
# its ACL to the running user + SYSTEM, and records the EFFECTIVE ACLs of every runtime
# store. Writes audit_outputs/NEXUS_PRODUCTION_STORAGE_QUALIFICATION.md. Read-only on
# everything except the canary root it creates. Never prints file contents.
param(
    [string]$DataRoot = (Join-Path $env:LOCALAPPDATA 'NEXUS\canary\data'),
    [string]$RepoRoot = (Split-Path -Parent $PSScriptRoot)
)
$ErrorActionPreference = 'Stop'
$me = [System.Security.Principal.WindowsIdentity]::GetCurrent().Name
$isAdmin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)

$stores = [ordered]@{
    reports            = Join-Path $DataRoot 'reports'
    operational_kb     = Join-Path $DataRoot 'kb'
    bulk_checkpoints   = Join-Path $DataRoot 'bulk'
    run_artifacts      = Join-Path $DataRoot 'runs'
    temporary_worker   = Join-Path $DataRoot 'temporary\axon'
    logs               = Join-Path $DataRoot 'logs'
}
$readOnlyStores = [ordered]@{
    trusted_knowledge      = Join-Path $RepoRoot 'app\knowledge'
    historical_guidance_kb = Join-Path $RepoRoot 'kb'
    validation_answer_key  = Join-Path $RepoRoot 'golden_cases'
    retrieval_cache        = '(in-memory only; config.NEXUS_ENABLE_RETRIEVAL_CACHE, no disk path)'
}

New-Item -ItemType Directory -Force -Path $DataRoot | Out-Null
foreach ($p in $stores.Values) { New-Item -ItemType Directory -Force -Path $p | Out-Null }
# Restrict the root: remove inheritance, grant only the current user and SYSTEM.
& icacls $DataRoot /inheritance:r /grant:r "${me}:(OI)(CI)F" "SYSTEM:(OI)(CI)F" /T /Q | Out-Null

function Describe-Acl([string]$path) {
    if (-not (Test-Path -LiteralPath $path)) { return @{ exists = $false; entries = @(); others = @() } }
    $acl = Get-Acl -LiteralPath $path
    $entries = @()
    $others = @()
    foreach ($ace in $acl.Access) {
        $id = $ace.IdentityReference.Value
        $entries += ('{0}:{1}:{2}' -f $id, $ace.AccessControlType, $ace.FileSystemRights)
        if ($id -ne $me -and $id -notin @('NT AUTHORITY\SYSTEM', 'BUILTIN\Administrators')) { $others += $id }
    }
    return @{ exists = $true; owner = $acl.Owner; entries = $entries; others = ($others | Sort-Object -Unique); inherited = ($acl.Access | Where-Object IsInherited).Count }
}

function Probe-RW([string]$path) {
    try {
        $f = Join-Path $path ('.nexus_acl_probe_' + [guid]::NewGuid().ToString('N'))
        Set-Content -LiteralPath $f -Value 'probe' -NoNewline
        $r = Get-Content -LiteralPath $f -Raw
        Remove-Item -LiteralPath $f -Force
        return ($r -eq 'probe')
    } catch { return $false }
}

$lines = @()
$lines += '# NEXUS Production Storage Qualification'
$lines += ''
$lines += "Generated $(Get-Date -Format 'yyyy-MM-dd HH:mm') by `$me = $me (admin shell: $isAdmin). Host: $env:COMPUTERNAME."
$lines += "Canary data root: ``$DataRoot`` (LOCALAPPDATA; outside OneDrive sync). The development stores under the"
$lines += 'repository (output/, kb/, autohsd_runs/, audit_outputs/) are NOT the canary stores; they live under a'
$lines += 'OneDrive-synchronised path and are reported here only for comparison.'
$lines += ''
$lines += '## Canary runtime stores (writable, per-user root)'
$lines += ''
$lines += '| Store | Path | Exists | Owner | Non-owner principals (other than SYSTEM/Administrators) | Inherited ACEs | Write/read probe | Cleanup | Retention | Backup | Sensitive content |'
$lines += '|-------|------|--------|-------|-------------------------------------------------------|----------------|------------------|---------|-----------|--------|-------------------|'
$meta = @{
    reports          = @('none automatic (reports persist)', 'NONE CONFIGURED - operator policy required', 'operator (contains HSD text; redacted credential values)', 'HSD ticket text + decoded logs; credentials redacted at ingest')
    operational_kb   = @('none automatic', 'NONE CONFIGURED', 'operator (learned KB sqlite)', 'ticket-derived signatures')
    bulk_checkpoints = @('job-scoped; checkpoints persist', 'NONE CONFIGURED', 'operator', 'HSD ids + status; no credentials')
    run_artifacts    = @('none automatic', 'NONE CONFIGURED', 'operator', 'collected logs (may contain hostnames/usernames)')
    temporary_worker = @('deleted in finally (axon_record.rmtree); worker Pipe not disk', 'transient', 'not required', 'downloaded recordings')
    logs             = @('none automatic', 'NONE CONFIGURED', 'operator', 'no secrets: TLS errors replaced by TLS_VERIFICATION_FAILED')
}
$unqualified = @()
foreach ($k in $stores.Keys) {
    $p = $stores[$k]; $d = Describe-Acl $p; $rw = Probe-RW $p
    $others = if ($d.others.Count) { ($d.others -join '; ') } else { 'none' }
    if ($d.others.Count -or -not $rw) { $unqualified += $k }
    $m = $meta[$k]
    $lines += "| $k | ``$p`` | $($d.exists) | $($d.owner) | $others | $($d.inherited) | $rw | $($m[0]) | $($m[1]) | $($m[2]) | $($m[3]) |"
}
$lines += ''
$lines += '## Read-only inputs (repository-resident)'
$lines += ''
$lines += '| Input | Path | Exists | Owner | Non-owner principals | Note |'
$lines += '|-------|------|--------|-------|----------------------|------|'
foreach ($k in $readOnlyStores.Keys) {
    $p = $readOnlyStores[$k]
    if ($p -like '(*') { $lines += "| $k | $p | n/a | n/a | n/a | not persisted |"; continue }
    $d = Describe-Acl $p
    $others = if ($d.others.Count) { ($d.others -join '; ') } else { 'none' }
    $note = switch ($k) { 'validation_answer_key' { 'must stay outside NEXUS_DATA_ROOT (config.validate_data_isolation VALIDATION_DATA_MUST_BE_SEPARATE)' } 'historical_guidance_kb' { 'development KB; canary uses operational_kb under the data root' } default { 'shipped with the release' } }
    $lines += "| $k | ``$p`` | $($d.exists) | $($d.owner) | $others | $note |"
}
$lines += ''
$lines += '## Development stores (comparison only, OneDrive-synchronised)'
$lines += ''
$lines += '| Store | Path | Non-owner principals | Inherited ACEs |'
$lines += '|-------|------|----------------------|----------------|'
foreach ($rel in @('output', 'kb', 'autohsd_runs', 'audit_outputs')) {
    $p = Join-Path $RepoRoot $rel; $d = Describe-Acl $p
    $others = if ($d.others.Count) { ($d.others -join '; ') } else { 'none' }
    $lines += "| $rel | ``$p`` | $others | $($d.inherited) |"
}
$lines += ''
$lines += '## Findings'
$lines += ''
$lines += "- Effective ACL on the canary root is restricted to ``$me`` and ``NT AUTHORITY\SYSTEM`` with inheritance removed (icacls /inheritance:r). Administrators of the host retain takeover ability by design of Windows; this is not a per-user guarantee against local administrators."
$lines += '- Actor/run separation: reports are written under a SHA-256(actor) directory and downloads require the same actor; bulk jobs record owner; run_id is attached to every analysis result.'
$lines += '- Encryption: NOT VERIFIED. No BitLocker/EFS inspection was performed by this script; do not claim encryption at rest.'
$lines += '- Retention: NO automatic retention/cleanup exists for reports, KB, bulk checkpoints, runs or logs; temporary worker downloads are removed deterministically. An operator retention policy is required before any multi-week canary.'
$lines += '- Backup: not configured; the canary root is disposable test data owned by the operator.'
$lines += '- Shared-host scope: the ACL above isolates the OS user, not individual humans behind a shared service account. Multi-user hosting remains SHARED_HOST_ACTOR_IDENTITY_BLOCKED.'
$verdict = if ($unqualified.Count -eq 0) { 'DATA_ISOLATION_QUALIFIED_SINGLE_USER_HOST' } else { 'DATA_ISOLATION_NOT_QUALIFIED (' + ($unqualified -join ', ') + ')' }
$lines += ''
$lines += "## Verdict: $verdict"
$lines += ''
$lines += 'Scope of the verdict: a single-user Windows host where the canary operator is the only interactive user of the data root, with the NEXUS service running as that same user. It does not qualify shared/multi-user hosting, encryption at rest, or retention.'
$out = Join-Path $RepoRoot 'audit_outputs\NEXUS_PRODUCTION_STORAGE_QUALIFICATION.md'
Set-Content -LiteralPath $out -Value ($lines -join "`n") -Encoding UTF8
Write-Output $verdict
Write-Output "root=$DataRoot"
