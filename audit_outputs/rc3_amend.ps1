param([string]$Dev)
$rc3 = Join-Path $env:LOCALAPPDATA 'NEXUS\rc\nexus-canary-rc3'
Set-Location $Dev
powershell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $Dev 'audit_outputs\build_release_candidate.ps1') -Rc $rc3 -Version '1.0.0-rc.3' *> $null
git -C $rc3 add -A 2>$null
git -C $rc3 commit -q --amend --no-edit 2>$null
"HEAD " + (git -C $rc3 rev-parse HEAD)
"dirty " + (git -C $rc3 status --porcelain | Measure-Object).Count
git -C $rc3 log --oneline -3
