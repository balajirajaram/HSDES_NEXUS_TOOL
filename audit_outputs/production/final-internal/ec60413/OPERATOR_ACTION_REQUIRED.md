# OPERATOR_ACTION_REQUIRED: isolated worker

Status: `OFFLINE_WORKER_ISOLATION_BLOCKED`. No worker launch command is authorized. These instructions apply to worker provisioning, not production validation.

## What is missing

The Windows feature inventory returned `InstallState=2` (disabled) for `Microsoft-Hyper-V-All` and `Containers-DisposableClientVM`; it returned no Application Guard row. HvHost, BFE and MpsSvc were running. No NEXUS-named effective firewall rule was returned. No approved broker was identified in the release checkout or top-level local qualification directory. These observations are not a machine-wide or enterprise inventory. The existing process worker has a function allowlist and timeouts, but uses Python multiprocessing under the caller's identity. It is not suitable for upstream code. Availability of AppContainer APIs or a running filtering service does not establish per-worker policy, credential isolation, or telemetry.

Ask the endpoint/virtualization owner to allocate **one disposable, non-domain Windows guest on an existing approved managed hypervisor**, with a broker identity restricted to creating, observing and destroying that guest. No developer local admin, host-wide firewall exception, domain service account, developer profile mount or delegation of the user's identity is needed. If no managed pool is approved, its owner must approve/provision equivalent virtualization and supervisor policy first. Do not enable an optional feature on the developer workstation as a substitute.

## Supervisor obligations

- Keep the source snapshot and fixtures read-only; allow bounded scratch only. Do not mount parent data, real credential stores, browser profiles, environment, tokens, agents or holdout answers. No shared clipboard or guest-to-host command interface.
- No routed network or proxy. Enforce independent process-scoped filtering in the guest for local traffic as well: default deny both IP families and DNS, grant only the exact synthetic peer to the assigned process tree for one fixture, remove the grant on every termination path. Do not grant a global loopback exemption.
- Use synthetic endpoint and credential canaries with positive controls. A missing target, connection refused, absent variable, failed name resolution, or guest-written zero counter alone does not prove enforcement. No real credential enumeration, public/corporate probe, or production operation.
- Enforce scratch/CPU/output/time quotas, tree termination and a supervisor kill switch. Capture bounded, sanitized evidence outside the guest, including start/end, operation, expected and actual result, OS error or reason not applicable, destination class, PID/child PID, peer counts, and independent filesystem and network observations.
- The verifier generates a fresh 32-byte random challenge *before* the run, stores it independently, and consumes it once. The supervisor signs only its own observations, never a guest-authored probe summary. Obtain the approved RSA certificate fingerprint, image hash, and policy hash out of band. Do not take expected values from the report. Sign raw UTF-8 JSON bytes using RSA PKCS#1 v1.5/SHA-256. Transport the public DER certificate and binary signature, never a private key.

## Offline report retest (not admission)

From the release root, with all inputs staged on local storage and the variables supplied by the verifier/operator:

```powershell
& .\tools\qualification\check_worker_report.ps1 -Report $report -Signature $signature -SupervisorCertificate $publicCert -SignerSha256 $approvedCertHash -PolicySha256 $approvedPolicyHash -ImageSha256 $approvedImageHash -Commit (git rev-parse HEAD) -Challenge $issuedChallenge
```

Report fields: `schema=nexus.worker-probes.v1`, `commit`, `policy_sha256`, `image_sha256`, `challenge`, `supervisor_run_id`, `worker_version`, `probes`. Use the exact named probe matrix in the checker. Each probe includes `name`, `actual`, `observer=supervisor`, boolean `canary_verified`, integer `pid`, and `trace_sha256`. Denials include `denial_evidence`; the assigned peer includes its observed `peer_count`; the reaped child includes `child_pid`. Retain the underlying traces separately. Do not include secrets in any report or trace.

A signature mismatch, incomplete matrix or wrong binding fails. `SUPERVISOR_REPORT_VERIFIED_FOR_REVIEW` verifies report bytes and selected claims only: it does not inspect a hypervisor, verify trace bytes, establish policy sufficiency, check online revocation, enforce nonce consumption or authorize execution. Review the actual policy, independent traces and their hashes, run chronology, lifecycle and negative controls, including failed/cancelled fixtures. Then integrate an independently reviewed broker and receipt verifier; until then the existing admission refusal stays in force. No candidate or production command follows from this retest.