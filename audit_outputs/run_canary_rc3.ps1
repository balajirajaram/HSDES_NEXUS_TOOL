param(
    [Parameter(Mandatory)][ValidateSet('Probe', 'Case')][string]$Mode,
    [string]$HsdId = '',
    [int]$CaseTimeoutSeconds = 900,
    [string]$CheckpointName = 'NEXUS_RC3_CANARY_CHECKPOINT.json'
)
# Loads the frozen rc.3 canary environment (read-only) and runs EITHER the one-shot live read probe OR ONE blind canary
# case from the rc.3 worktree. Never writes to HSDES. SESSION_SECRET is generated per run and never persisted.
$ErrorActionPreference = 'Stop'
$rc  = Join-Path $env:LOCALAPPDATA 'NEXUS\rc\nexus-canary-rc3'
$py  = Join-Path $env:LOCALAPPDATA 'NEXUS\rc\venv_rc\Scripts\python.exe'
$dev = Split-Path -Parent $PSScriptRoot
$cfg = Get-Content (Join-Path $dev 'audit_outputs\nexus_canary_env_rc3.json') | ConvertFrom-Json
foreach ($p in $cfg.PSObject.Properties) { if ($p.Name -ne '_note') { Set-Item -Path "Env:$($p.Name)" -Value $p.Value } }
$b = New-Object byte[] 48; [Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($b)
$env:SESSION_SECRET = [Convert]::ToBase64String($b)
$env:CANARY_DEV_ROOT = $dev
$env:CANARY_EXPECT_SHA = $cfg.NEXUS_COMMIT_SHA
$env:CANARY_EXPECT_VERSION = $cfg.NEXUS_RELEASE_VERSION
$env:CANARY_EXPECT_FP = (Get-Content (Join-Path $dev 'audit_outputs\NEXUS_RC3_BUILD_MANIFEST.json') -Raw | ConvertFrom-Json).configuration_fingerprint_sha256
$env:CANARY_CASE_TIMEOUT_S = "$CaseTimeoutSeconds"
$env:CANARY_CHECKPOINT_NAME = $CheckpointName
$env:PYTHONPATH = $rc
$env:PYTHONDONTWRITEBYTECODE = '1'
Set-Location $rc
if ($Mode -eq 'Probe') {
    $hsd = if ($HsdId) { $HsdId } else { '16031734105' }
    & $py (Join-Path $dev 'audit_outputs\canary_live_read_probe_rc2.py') $hsd (Join-Path $dev 'audit_outputs\NEXUS_RC3_LIVE_READ_PROBE.json')
} else {
    if (-not $HsdId) { throw 'Case mode requires -HsdId' }
    & $py (Join-Path $dev 'audit_outputs\canary_run_case.py') $HsdId
}
$code = $LASTEXITCODE
Remove-Item Env:SESSION_SECRET
Write-Output "HARNESS_EXIT=$code"
exit $code
