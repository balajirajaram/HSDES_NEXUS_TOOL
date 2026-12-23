param([ValidateSet('CheckCandidate','LiveRead')][string]$Action='CheckCandidate')
$ErrorActionPreference='Stop'
if ($Action -eq 'LiveRead') { throw 'BLOCKED: TLS_IMPLEMENTATION_INCOMPLETE; no production transport may be substituted.' }
$manifest=Get-Content (Join-Path $PSScriptRoot 'NEXUS_RELEASE_MANIFEST.json') -Raw | ConvertFrom-Json
$repo=Join-Path $env:LOCALAPPDATA 'NEXUS/rc/nexus-overnight'
$head=git -C $repo rev-parse HEAD
if ($LASTEXITCODE -or $head -ne $manifest.commit) {throw 'Candidate SHA mismatch'}
$dirty=git --no-optional-locks -C $repo status --porcelain --untracked-files=all
if ($LASTEXITCODE -or $dirty) {throw 'Candidate is not clean'}
if ((git -C $repo rev-parse 'HEAD^{tree}') -ne $manifest.tree) {throw 'Tree mismatch'}
"Local candidate identity verified: $head. Production validation remains blocked."