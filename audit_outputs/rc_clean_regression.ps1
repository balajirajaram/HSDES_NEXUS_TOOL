param([string]$Rc, [string]$Dev)
$py = Join-Path $env:LOCALAPPDATA 'NEXUS\rc\venv_rc\Scripts\python.exe'
if (git -C $Rc status --porcelain --untracked-files=all) { 'REGRESSION_REFUSED_UNCOMMITTED_FILES'; exit 3 }
Set-Location $Rc
$env:PYTHONDONTWRITEBYTECODE = '1'; $env:PYTHONPATH = $Rc; $env:PYTHON_DOTENV_DISABLED = '1'; $env:NEXUS_RUNTIME_MODE = 'development'
$env:SESSION_SECRET = 'p0-validation-synthetic-secret-never-print'; $env:HSDES_WRITE_ENABLED = 'false'; $env:AUTOHSD_ALLOW_SSH_COLLECTION = 'false'
$env:NEXUS_HSDES_CA_BUNDLE = (Join-Path $Dev 'intel_chain.pem')
$out = Join-Path $env:TEMP 'rc3_clean'; New-Item -ItemType Directory -Force $out | Out-Null
$env:KB_DB_PATH = (Join-Path $out 'k1.sqlite'); if (Test-Path $env:KB_DB_PATH) { Remove-Item $env:KB_DB_PATH -Force }
& $py -m pytest tests/ -q --no-header -p no:cacheprovider *> (Join-Path $out 'pytest.txt'); "pytest exit=$LASTEXITCODE"
$env:KB_DB_PATH = (Join-Path $out 'k2.sqlite'); if (Test-Path $env:KB_DB_PATH) { Remove-Item $env:KB_DB_PATH -Force }
& $py -m unittest discover -s tests -p "test_*.py" *> (Join-Path $out 'unittest.txt'); "unittest exit=$LASTEXITCODE"
$env:KB_DB_PATH = (Join-Path $out 'k3.sqlite'); if (Test-Path $env:KB_DB_PATH) { Remove-Item $env:KB_DB_PATH -Force }
& $py -m tools.rca_benchmark --dir golden_cases --no-attachments --gate-tier core --verbose *> (Join-Path $out 'bench.txt'); "benchmark exit=$LASTEXITCODE"
& $py -m tools.release_metrics *> (Join-Path $out 'relmetrics.txt'); "release_metrics exit=$LASTEXITCODE"
git checkout -- autohsd_runs 2>$null; git clean -fdq
"rc dirty after cleanup: " + (git status --porcelain | Measure-Object).Count

