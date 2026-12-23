param([string]$Dev)
# Stage 0/1 launcher: verify the frozen rc.3 build, create the (empty) production learning root, run the read-only inventory.
$rc = Join-Path $env:LOCALAPPDATA 'NEXUS\rc\nexus-canary-rc3'
$py = Join-Path $env:LOCALAPPDATA 'NEXUS\rc\venv_rc\Scripts\python.exe'
$prod = Join-Path $env:LOCALAPPDATA 'NEXUS\production_learning\data'
if ((git -C $rc rev-parse HEAD) -ne '702b2893e88b6a07a9fc0e4e3aab28d1254cf99d' -or ((git -C $rc status --porcelain | Measure-Object).Count -ne 0)) { 'CANARY_ABORTED_CONFIGURATION_MISMATCH'; exit 3 }
if (-not (Test-Path $prod)) { & (Join-Path $Dev 'audit_outputs\qualify_production_storage.ps1') -DataRoot $prod -RepoRoot $Dev | Out-Null }
$env:PL_DEV_ROOT = $Dev; $env:PL_PROD_ROOT = $prod; $env:PYTHONPATH = $rc; $env:PYTHONDONTWRITEBYTECODE = '1'
Push-Location $rc
& $py (Join-Path $Dev 'audit_outputs\production_learning\pl_stage1_inventory.py') 2>$null
Pop-Location
"rc3 dirty: " + (git -C $rc status --porcelain | Measure-Object).Count
