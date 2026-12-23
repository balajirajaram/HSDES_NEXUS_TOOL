# Ports only the intended NEXUS release files from the development tree into the clean
# release worktree, classifying every dirty entry. Never touches the development tree.
param(
    [string]$Dev = (Split-Path -Parent $PSScriptRoot),
    [string]$Rc = (Join-Path $env:LOCALAPPDATA 'NEXUS\rc\nexus-canary-rc1'),
    [string]$Version = '1.0.0-rc.1'
)
$ErrorActionPreference = 'Stop'
Push-Location $Dev
$entries = git status --porcelain -uall | ForEach-Object { [pscustomobject]@{ status = $_.Substring(0,2).Trim(); path = $_.Substring(3).Trim('"') } }
Pop-Location

function Classify([string]$p) {
    switch -Regex ($p) {
        '^app/static/'                               { return 'PRODUCTION_CODE' }
        '^app/knowledge/.*\.json$'                   { return 'REQUIRED_SCHEMA' }
        '^app/decoders/.*\.json$'                    { return 'REQUIRED_SCHEMA' }
        '^app/.*\.(py|json)$'                        { return 'PRODUCTION_CODE' }
        '^platform_taxonomy\.py$'                    { return 'PRODUCTION_CODE' }
        '^option-d-copilot/(src|templates)/'         { return 'PRODUCTION_CODE' }
        '^option-d-copilot/README\.md$'              { return 'DOCUMENTATION' }
        '^tests/.*\.py$'                             { return 'TEST' }
        '^tests/fixtures/.*\.json$'                  { return 'TEST' }
        '^tools/.*\.py$'                             { return 'RUNTIME_TOOL' }
        '^scripts/.*\.py$'                           { return 'RUNTIME_TOOL' }
        '^schemas/'                                  { return 'REQUIRED_SCHEMA' }
        '^config/.*\.example\.(yaml|env)$'           { return 'CONFIG' }
        '^requirements(-production)?\.txt$'          { return 'CONFIG' }
        '^(README\.md|HSDES_NEXUS_GUIDE\.md|NEXUS_RELEASE_CANDIDATE_CHECKLIST\.md|NEXUS_SKILL_INTEGRATION_DECISION\.md|docs/.*\.md|\.github/.*)$' { return 'DOCUMENTATION' }
        '^golden_cases/'                             { return 'VALIDATION_DATA_PRE_EXISTING_USER_WORK' }
        '^audit_outputs/'                            { return 'AUDIT_ONLY' }
        '^(autohsd_runs|logs|bulk_validation.*|bulk_smoke_test.*|release_evidence|nexus_injection_validate|golden_review|real_batch_evidence_validate.*|output|kb)/' { return 'GENERATED' }
        '\.(csv|html|pptx|txt)$'                     { return 'GENERATED' }
        '^(option-c-sso|presentation)/'              { return 'PRE_EXISTING_USER_WORK' }
        '^log_extractor_escalation_repro\.py$'       { return 'TEMPORARY' }
        '\.crt$'                                     { return 'PRE_EXISTING_USER_WORK' }
        default                                      { return 'PRE_EXISTING_USER_WORK' }
    }
}
$ship = @('PRODUCTION_CODE','CONFIG','TEST','RUNTIME_TOOL','DOCUMENTATION','REQUIRED_SCHEMA','VALIDATION_DATA_PRE_EXISTING_USER_WORK')
$rows = @()
foreach ($e in $entries) {
    $cls = Classify $e.path
    $action = if ($cls -in $ship) { if ($e.status -eq 'D') { 'DELETE_IN_RC' } else { 'COPY_TO_RC' } } else { 'EXCLUDED' }
    $rows += [pscustomobject]@{ status = $e.status; path = $e.path; classification = $cls; action = $action }
    if ($action -eq 'COPY_TO_RC') {
        $src = Join-Path $Dev $e.path; $dst = Join-Path $Rc $e.path
        New-Item -ItemType Directory -Force -Path (Split-Path $dst) | Out-Null
        Copy-Item -LiteralPath $src -Destination $dst -Force
    } elseif ($action -eq 'DELETE_IN_RC') {
        $dst = Join-Path $Rc $e.path; if (Test-Path $dst) { Remove-Item -LiteralPath $dst -Force }
    }
}
# Release marker (committed) and dependency snapshot placeholder are added by the caller.
Set-Content -LiteralPath (Join-Path $Rc 'VERSION') -Value $Version -NoNewline -Encoding ASCII
$rows | Export-Csv -LiteralPath (Join-Path $Dev 'audit_outputs\NEXUS_RC_CHANGE_CLASSIFICATION.csv') -NoTypeInformation -Encoding UTF8
$rows | Group-Object classification | Sort-Object Count -Descending | ForEach-Object { '{0,-42} {1,5}  {2}' -f $_.Name, $_.Count, (($_.Group | Group-Object action | ForEach-Object { "$($_.Name)=$($_.Count)" }) -join ' ') }
