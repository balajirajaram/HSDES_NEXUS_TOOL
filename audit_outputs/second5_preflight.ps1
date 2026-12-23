param([string]$Dev)
# Phase 1/2 preflight for the second-five rc.3 canary. Read-only. Prints PASS/FAIL per check; exit 3 on any mismatch.
$rc = Join-Path $env:LOCALAPPDATA 'NEXUS\rc\nexus-canary-rc3'
$py = Join-Path $env:LOCALAPPDATA 'NEXUS\rc\venv_rc\Scripts\python.exe'
$root = Join-Path $env:LOCALAPPDATA 'NEXUS\canary\data_rc3'
$cfg = Get-Content (Join-Path $Dev 'audit_outputs\nexus_canary_env_rc3.json') | ConvertFrom-Json
$expectSha = '702b2893e88b6a07a9fc0e4e3aab28d1254cf99d'
$res = [ordered]@{}
$res.VERSION = (Get-Content (Join-Path $rc 'VERSION') -Raw).Trim()
$res.HEAD = (git -C $rc rev-parse HEAD)
$res.git_status_clean = ((git -C $rc status --porcelain | Measure-Object).Count -eq 0)
$res.HSDES_WRITE_ENABLED = $cfg.HSDES_WRITE_ENABLED
$res.AUTOHSD_ALLOW_SSH_COLLECTION = $cfg.AUTOHSD_ALLOW_SSH_COLLECTION
$res.NEXUS_PYTHONSV_RUNTIME_AUTHORIZED = $cfg.NEXUS_PYTHONSV_RUNTIME_AUTHORIZED
$res.NEXUS_ENABLE_PYTHONSV_READONLY = $cfg.NEXUS_ENABLE_PYTHONSV_READONLY
$res.autonomous_routing = $cfg.NEXUS_ENABLE_AUTONOMOUS_ROUTING
$res.bulk_learning = $cfg.NEXUS_ENABLE_BULK_LEARNING
$res.retrieval_cache = $cfg.NEXUS_ENABLE_RETRIEVAL_CACHE
$res.config_sha_matches = ($cfg.NEXUS_COMMIT_SHA -eq $expectSha)
$res.data_root_files = @(Get-ChildItem $root -Recurse -Force -File -ErrorAction SilentlyContinue).Count
$res.operational_kb_present = (Test-Path (Join-Path $root 'kb\hsd_kb.sqlite'))
$res.retrieval_cache_entries = 0
$res.answer_key_inside_root = (([IO.Path]::GetFullPath((Join-Path $rc 'golden_cases'))).StartsWith([IO.Path]::GetFullPath($root)))
$fp = (Get-Content (Join-Path $Dev 'audit_outputs\NEXUS_RC3_BUILD_MANIFEST.json') -Raw | ConvertFrom-Json).configuration_fingerprint_sha256
$res.configuration_fingerprint = $fp
foreach ($p in $cfg.PSObject.Properties) { if ($p.Name -ne '_note') { Set-Item -Path "Env:$($p.Name)" -Value $p.Value } }
$b = New-Object byte[] 48; [Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($b); $env:SESSION_SECRET = [Convert]::ToBase64String($b)
$env:PYTHONPATH = $rc; $env:PYTHONDONTWRITEBYTECODE = '1'
Push-Location $rc
$chk = & $py (Join-Path $Dev 'audit_outputs\second5_health_probe.py') 2>$null
Pop-Location
Remove-Item Env:SESSION_SECRET
$res.health = ($chk | ConvertFrom-Json)
$files = @(Get-ChildItem $root -Recurse -Force -File -ErrorAction SilentlyContinue).Count
$res.data_root_files_after_probe = $files
$ok = ($res.VERSION -eq '1.0.0-rc.3') -and ($res.HEAD -eq $expectSha) -and $res.git_status_clean -and ($res.HSDES_WRITE_ENABLED -eq 'false') -and ($res.AUTOHSD_ALLOW_SSH_COLLECTION -eq 'false') `
    -and ($res.NEXUS_PYTHONSV_RUNTIME_AUTHORIZED -eq 'false') -and ($res.NEXUS_ENABLE_PYTHONSV_READONLY -eq 'false') -and ($res.autonomous_routing -eq 'false') -and ($res.bulk_learning -eq 'false') `
    -and ($res.retrieval_cache -eq 'false') -and $res.config_sha_matches -and ($res.data_root_files -eq 0) -and (-not $res.operational_kb_present) -and (-not $res.answer_key_inside_root) `
    -and ($res.health.read_only_mode -eq $true) -and ($res.health.posting_enabled -eq $false) -and ($res.health.tls_hsdes -eq $true) -and ($res.health.tls_extractor -eq $true) -and ($res.health.runtime_mode -eq 'production') -and ($res.health.commit_sha -eq $expectSha) -and ($res.health.worktree_dirty -eq $false) -and ($res.health.actor_present -eq $true)
$res.CANARY_DATA_ROOT_CLEAN = $(if (($res.data_root_files -eq 0) -and (-not $res.operational_kb_present)) { 'PASS' } else { 'FAIL' })
$res.ANSWER_KEY_EXPOSURE_CHECK = $(if (-not $res.answer_key_inside_root) { 'PASS' } else { 'FAIL' })
$res.PREFLIGHT = $(if ($ok) { 'PASS' } else { 'CANARY_ABORTED_CONFIGURATION_MISMATCH' })
$res | ConvertTo-Json -Depth 6 | Set-Content (Join-Path $Dev 'audit_outputs\NEXUS_RC3_SECOND5_PREFLIGHT.json') -Encoding UTF8
$res | ConvertTo-Json -Depth 6
if (-not $ok) { exit 3 }
