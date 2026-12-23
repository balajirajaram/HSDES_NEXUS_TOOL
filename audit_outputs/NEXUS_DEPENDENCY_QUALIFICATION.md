# NEXUS Dependency Qualification

Date: 2026-11-06. Release candidate: branch `release/nexus-canary-rc1`, commit
`706f3134949a8466124ab72d756886fc3c8bacca`, version `1.0.0-rc.1`.

## Method

1. A fresh virtual environment (`%LOCALAPPDATA%\NEXUS\rc\venv_rc`, Python 3.14.3, base interpreter
   `C:\Python314\python.exe`) was created with no reference to the developer `.venv`.
2. `pip install -r requirements-production.txt pytest` from the clean RC worktree (exit 0).
3. The complete test suite, unittest discovery, the 48-case Golden benchmark, `tools.release_metrics`
   and the production-mode startup validation were executed from the RC using only that environment.

Result: **635 passed, 5 skipped, 135 subtests** (pytest); **635 OK** (unittest); benchmark and
release metrics ran to completion. The 5 skips are `tests/test_failure_ledger_invariants.py`, which
reads `audit_outputs/FINAL_GOLDEN_FAILURE_LEDGER.csv` - an audit artifact deliberately excluded from
the release tree. No `ModuleNotFoundError` occurred: production NEXUS imports nothing outside the
production pins.

## Production pins (`requirements-production.txt`)

fastapi 0.139.0, uvicorn 0.50.2, httpx 0.28.1, pydantic 2.13.4, python-dotenv 1.2.2, itsdangerous 2.2.0,
python-multipart 0.0.32, requests 2.34.2, requests-kerberos 0.15.0, requests-negotiate-sspi 0.5.2 (Windows),
Markdown 3.10.3. Deliberately excluded from the read-only service: paramiko, pywinrm (interactive
NUC/PythonSV collection; guarded imports, SSH collection is OFF).

## Resolved snapshot (`pip freeze --all`, 39 packages)

Recorded verbatim in `NEXUS_CANARY_BUILD_MANIFEST.json -> dependency_snapshot.packages`. Transitive
packages pulled by the pins: annotated-doc, annotated-types, anyio, certifi, cffi, charset-normalizer,
click, colorama, cryptography, h11, httpcore, idna, iniconfig, packaging, pip, pluggy, pycparser,
pydantic_core, Pygments, pypiwin32, pyspnego, pytest (test only), pywin32, sspilib, starlette,
typing-inspection, typing_extensions, urllib3.

This is a direct-pin lock plus a recorded resolution, not a hash-verified transitive lock
(`--require-hashes`). That remains a P1 item.

## pypdf

`pypdf` was installed into the developer `.venv` only, for one read-only text extraction of the SPR EDS
PDF (`audit_outputs/extract_pdf_text.py`). A repository-wide search finds no import of `pypdf`,
`fitz`, `PyPDF2` or `pdfplumber` in `app/`, `tools/`, `tests/` or `option-d-copilot/src/`. Decision:
**not a production dependency - kept out of `requirements.txt` and `requirements-production.txt`.** It is
absent from the fresh RC environment, and the RC passed every test without it.

## Credentials in package configuration

`requirements*.txt`, `config/*.example.*` and `.env.example` were covered by the RC secret scan
(`nexus_rc_secret_scan.json`): 0 unexplained findings; no index URLs with embedded credentials.

## Verdict: DEPENDENCY_QUALIFICATION_PASS (direct-pin lock; hash lock is P1)
