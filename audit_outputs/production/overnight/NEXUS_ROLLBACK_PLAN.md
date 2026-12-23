# Offline rollback reference

There was no deployment, database mutation in production, or production configuration change to roll back. Preserve both the overnight branch and the clean Phase-1 checkout. To obtain the baseline sources without changing either:

```powershell
$repo = Join-Path $env:LOCALAPPDATA 'NEXUS/rc/nexus-overnight'
$dest = Join-Path $env:TEMP ('nexus-baseline-' + [guid]::NewGuid().ToString('N'))
git -C $repo worktree add --detach $dest a3c053dcd5f1b6e0f03a18fb1cf0f2113b51098e
if ($LASTEXITCODE) { throw 'Baseline checkout failed' }
git -C $dest rev-parse HEAD
```

This is a source rollback, not a live-service or knowledge-store restore. Restore a backup only to an isolated scratch root and verify checksums, ACL and record counts there before requesting an operational change.