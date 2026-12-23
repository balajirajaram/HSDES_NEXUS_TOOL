param([string]$Dev)
$rc3 = Join-Path $env:LOCALAPPDATA 'NEXUS\rc\nexus-canary-rc3'
$py = Join-Path $env:LOCALAPPDATA 'NEXUS\rc\venv_rc\Scripts\python.exe'
$dpy = Join-Path $Dev '.venv\Scripts\python.exe'
$tmp = Join-Path $env:TEMP 'rc3_synth_out'; if (Test-Path $tmp) { Remove-Item $tmp -Recurse -Force }
Set-Location $rc3
$env:PYTHONDONTWRITEBYTECODE = '1'; $env:PYTHONPATH = $rc3; $env:NEXUS_HSDES_CA_BUNDLE = (Join-Path $Dev 'intel_chain.pem')
& $py (Join-Path $Dev 'audit_outputs\rc3_synthetic_scan.py') $tmp 2>&1 | Select-String 'sentinel matches'
Remove-Item Env:NEXUS_HSDES_CA_BUNDLE
Set-Location $Dev
foreach ($pair in @(@($tmp, 'nexus_rc3_secret_scan_synthetic.json'), @((Join-Path $env:LOCALAPPDATA 'NEXUS\canary\data_rc3'), 'nexus_rc3_secret_scan_dataroot.json'))) {
    "scan " + (Split-Path -Leaf $pair[0]) + ":"
    & $dpy (Join-Path $Dev 'audit_outputs\nexus_secret_scan.py') $pair[0] (Join-Path $Dev ('audit_outputs\' + $pair[1])) 2>&1 | Select-String 'unexplained_secret_findings|files_scanned'
}
"rc3 dirty: " + (git -C $rc3 status --porcelain | Measure-Object).Count
