param([Parameter(Mandatory)][string]$HsdId)
# Loads the frozen canary environment (read-only) and runs ONE blind canary analysis from the RC.
$ErrorActionPreference = 'Stop'
$rc  = Join-Path $env:LOCALAPPDATA 'NEXUS\rc\nexus-canary-rc1'
$py  = Join-Path $env:LOCALAPPDATA 'NEXUS\rc\venv_rc\Scripts\python.exe'
$dev = Split-Path -Parent $PSScriptRoot
$cfg = Get-Content (Join-Path $dev 'audit_outputs\nexus_canary_env.json') | ConvertFrom-Json
foreach ($p in $cfg.PSObject.Properties) { if ($p.Name -ne '_note') { Set-Item -Path "Env:$($p.Name)" -Value $p.Value } }
$b = New-Object byte[] 48; [Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($b)
$env:SESSION_SECRET = [Convert]::ToBase64String($b)
$env:CANARY_DEV_ROOT = $dev
$env:PYTHONPATH = $rc
Set-Location $rc
& $py (Join-Path $dev 'audit_outputs\canary_run_one.py') $HsdId
$code = $LASTEXITCODE
Remove-Item Env:SESSION_SECRET
Write-Output "HARNESS_EXIT=$code"
exit $code
