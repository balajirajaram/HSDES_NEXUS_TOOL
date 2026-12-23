# Workstream B: partial offline qualification

No upstream implementation ran. No live, real-HSD, release, or production qualification is claimed. The audit reads pinned local Git blobs; it is not a sandbox for executing them.

| Observation | Result |
| --- | --- |
| Frozen required wave | 7 skill identities, 13 implementation pins; duplicates retained |
| Current integrity checks | 13/13 manifest SHA-256 digests matched the frozen record |
| Other inventoried assets | 121 blobs read and hashed at the pins; not an independent dependency-closure or license check |
| Per-pin profiles | 260 rows: 13 integrity passes, 247 not run. Historical outcomes retained separately |
| Required register | 142 distinct required IDs: 98 implemented/not qualified, 6 integrated/validation failed, 8 not configured, 25 access blocked, 5 dependency blocked |
| Production delta | 0 promotions; frozen register not modified |
| TDX | 2 positive and 4 negative regex controls passed in PowerShell using .NET regex. This does not test Python detection or dispatch |

`workstream_b_assets.json`, `workstream_b_profiles.json`, and `workstream_b_recount.json` contain the machine-readable results. Asset counts are per implementation pin, not a count of unique byte sequences. No old native, marketplace, or static pass was transferred to an upstream runtime profile.

## Reproduce from the workspace in PowerShell

```powershell
$base = 'audit_outputs/production/batch3/skill-source-reconciliation'
$rows = @{
    skills = @(Import-Csv "$base/NEXUS_REQUIRED_SKILLS_STATUS.csv")
    inventory = @(Import-Csv "$base/NEXUS_SKILL_SOURCE_INVENTORY.csv")
    profiles = @(Import-Csv "$base/NEXUS_SKILL_QUALIFICATION_RESULTS.csv")
    register = @(Import-Csv "$base/NEXUS_COMPLETE_FEATURE_REGISTER.csv")
}
$OutputEncoding = New-Object Text.UTF8Encoding($false)
$audit = "$env:LOCALAPPDATA\NEXUS\rc\nexus-full-closure-batch3\tools\qualification\phase1_skill_audit.cjs"
$rows | ConvertTo-Json -Depth 5 -Compress | node $audit (Get-Command git.exe).Source $env:NEXUS_SRC_REVIEW (Join-Path $PWD 'audit_outputs\production\phase1')
if ($LASTEXITCODE) { throw "Workstream B audit failed: $LASTEXITCODE" }
```

## Remaining gates

- No verified credential-free, network-denied runtime was available in this session. Clearing environment variables or limiting Git transports is not such isolation. No attempt was made to run upstream scripts, tests, instructions, or installation hooks.
- MCA/BIOS identical-fixture output comparisons; source-root/revision denial for BIOS, kernel and OpenBMC; HSD snapshot contradictions and partials; and query membership/ranking/recovery equivalence remain open for the upstream candidates. No source selected over another.
- Resource limits, fault isolation, runtime redaction/provenance, operation classification and verdict authority are not qualified by the hash audit. Real-case evaluation is not authorized.
- The candidate has a focused Python test `RequiredWave.test_tdx_kernel_intent` covering positive, negative, legacy alias and registry behavior. It was not run in this session. No iterative route or production promotion claim.
- Numbered B1-B14 acceptance definitions were not available in the recovered handoff. No numbered item is certified complete; reconcile with the operator's checklist before sign-off.