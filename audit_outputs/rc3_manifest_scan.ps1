param([string]$Dev)
$rc3 = Join-Path $env:LOCALAPPDATA 'NEXUS\rc\nexus-canary-rc3'
$py = Join-Path $env:LOCALAPPDATA 'NEXUS\rc\venv_rc\Scripts\python.exe'
$dpy = Join-Path $Dev '.venv\Scripts\python.exe'
$env:CANARY_ENV_JSON = (Join-Path $Dev 'audit_outputs\nexus_canary_env_rc3.json'); $env:PYTHONDONTWRITEBYTECODE = '1'; $env:PYTHON_DOTENV_DISABLED = '1'
& $dpy (Join-Path $Dev 'audit_outputs\build_canary_manifest.py') $rc3 $py (Join-Path $Dev 'audit_outputs\NEXUS_RC3_BUILD_MANIFEST.json') 2>&1 | Select-String '"commit_sha"|"release_version"|configuration_fingerprint|source_tree_sha256|source_manifest_count|packages:|worktree_clean'
Remove-Item Env:CANARY_ENV_JSON
& $dpy (Join-Path $Dev 'audit_outputs\nexus_secret_scan.py') $rc3 (Join-Path $Dev 'audit_outputs\nexus_rc3_secret_scan_source.json') 2>&1 | Select-String 'unexplained_secret_findings|files_scanned'
"rc3 dirty: " + (git -C $rc3 status --porcelain | Measure-Object).Count
