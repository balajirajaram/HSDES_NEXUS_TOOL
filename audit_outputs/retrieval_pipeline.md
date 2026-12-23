# NEXUS Single-HSD Retrieval Pipeline (verified from code)

_Verified 2026-10-22 against executable code (not inferred from names). Source of
truth for Phase 4 retrieval root-cause._

## Sequence (app/analyzer.analyze)

| # | Stage | Function / module | External dep | Timeout | Retries | Serial/Parallel | Failure behavior |
|---|---|---|---|---|---|---|---|
| 1 | HSDES metadata | `HSDESClient.get_article` → `_get_json`/`_kerberos_request` ([app/hsdes_client.py](app/hsdes_client.py#L158)) | HSDES REST | 45 s | none | serial | returns `{error, vpn_offline}`; analysis continues |
| 2 | Comments | included in the same `get_article` record (`comments` field) | HSDES REST | 45 s | none | serial | same as metadata |
| 3 | Attachment enumeration | `HSDESClient.list_attachments` (EQL `query/execution/eql`) ([app/hsdes_client.py](app/hsdes_client.py#L402)) | HSDES REST | 45 s | none | serial | returns `[]` on error |
| 4 | Cluster routing | `system_routing.decide_routing` ([app/analyzer.py](app/analyzer.py#L1127)) | none (local) | n/a | none | serial | Benchtop/unknown → no auto collection |
| 5 | Cluster Log Extractor | `cluster_log_extractor.retrieve_cluster_logs` ([app/cluster_log_extractor.py](app/cluster_log_extractor.py#L440)) | Log Extractor HTTP | 900 s (`NEXUS_LOG_EXTRACTOR_TIMEOUT_SECONDS`) | 3 (`MAX_ATTEMPTS`) | serial | `DOWNLOAD_FAILED` state; no SSH fallback |
| 6 | **Attachment download** | `retrieve_artifact` → `HSDESClient.fetch_attachment_text` ([app/hsdes_client.py](app/hsdes_client.py#L500)) | HSDES `/binary/<id>` | **90 s per file** | none | **SERIAL loop, up to `max_files=8`** | per-file `except: continue` |
| 7 | ZIP/gzip extraction | `_bytes_to_text` / `_zip_to_text` (in-process, recurse ≤2) ([app/hsdes_client.py](app/hsdes_client.py#L456)) | none (CPU) | none | none | serial | returns `""` on error |
| 8 | Axon recordings (optional) | `fetch_axon_records` (CLI) | `axon` CLI | CLI-bound | none | serial | skipped if no UUIDs / offline |
| 9 | Decode / machine evidence | `analyze_log`, `triage_logs` via `asyncio.to_thread` ([app/analyzer.py](app/analyzer.py#L1232)) | none (CPU) | none | none | threaded | `decoded=None` on error |
| 10 | Report generation | report builders ([app/analyzer.py](app/analyzer.py#L1497)) | none | none | none | serial | n/a |

## Key finding (stage 6)

`fetch_attachment_text` downloads attachments **one at a time**:

```python
for a in items[:max_files]:          # up to 8 attachments
    data = await self.download_binary(rid)   # kerberos thread, timeout=90s each
```

Worst case ≈ `8 × 90 s = 720 s`, far above the pilot's 220 s bound. Even a handful
of large SOL/PythonSV zips (up to `max_bytes = 8 MB` each) downloaded serially
exceeds budget. Stages 1–3 are single fast REST calls (45 s cap, proven fast on
the 9 completed pilot cases). Stage 5 (Log Extractor) is gated by routing and was
`CLASSIFICATION_REQUIRED` / not invoked for the pilot CWF/GNR cases.

## Hypothesis to confirm with timing

- Root cause candidate: **SERIAL_ATTACHMENT_PROCESSING** (client-side) amplified by
  **LARGE_ATTACHMENT_DOWNLOAD** (external backend latency per file).
- Delay location: **MIXED** — the serial loop is NEXUS client-side and fixable; the
  per-file latency is external backend.

## CONFIRMED root cause (measured on 14017597961)

Tenant `sighting_central` → `list_attachments` returns **17** files including
`core0_enabled_boot_efi.log` **40.9 MB**, `core0_enabled_boot_efi.csv` **31.5 MB**,
`core1_enabled_tor_timeout.csv` **31.5 MB**, plus several 2 MB tordumps.

Measured per-phase (full `analyze`, bounded):

| Phase | Time | Driver |
|---|---|---|
| metadata + comments | 0.3 s | fast |
| attachment enumeration | 0.8 s | fast |
| cluster Log Extractor | 1 ms | `NODE_UNAVAILABLE` (no HTTP) |
| **attachment download (serial, 8 files)** | **~69 s** | 2 MB + 31 MB + 41 MB files downloaded one at a time |
| **decode (`analyze_log`/`triage_logs`)** | **~370 s (289,154 lines)** | concatenated multi-MB logs scanned line by line — **dominant** |

Classification: **EXCESSIVE_FILE_SCAN** (dominant) + **SERIAL_ATTACHMENT_PROCESSING**
+ **LARGE_ATTACHMENT_DOWNLOAD**; delay **MIXED** (external download of 31-41 MB
files + client-side CPU decode).

## Minimum safe fix (retrieval layer only)

In `fetch_attachment_text`: (1) bounded-parallel downloads
(`NEXUS_ATTACHMENT_MAX_CONCURRENCY=4`) to cut serial download wall time; (2) a
bounded **total** ingestion budget (`NEXUS_ATTACHMENT_MAX_TOTAL_BYTES=12 MB`,
assembled in list order, preserving the existing per-file 8 MB cap) so the decode
input — and thus decode time — is bounded. No decode / RCA / ownership / confidence
/ KB / MCP / timeline logic is changed; a capped retrieval is partial, never "no
evidence".

## Before / after (14017597961, measured)

| Phase | Before | After |
|---|---|---|
| attachment download (`retrieving_persisted_logs`) | **69 s** (serial) | **23 s** (bounded-parallel, conc 4) |
| decode (`decoding_evidence`) | **289,154 lines — never completed** (TIMEOUT 220 s) | **54,204 lines — COMPLETED in 79 s** (12 MB ingestion cap) |
| reached | hard TIMEOUT at 220 s | decode done, `validating_evidence` at ~125 s |

The client-side **unbounded-decode root cause is eliminated** (decode now completes).
The full case is still **borderline**: one run completed through decode at 125 s,
another hit the 215 s internal cap. The remaining pressure is the **external**
download of three 31-41 MB attachments (variable 15-20 s each) plus the inherent
size of this 17-attachment case — classified `EXTERNAL_RETRIEVAL_BLOCKER`, not the
fixed client-side decode. The timeout is **not** raised to mask it.

## Phase I — six previous timeout cases (honest outcome)

| HSD | After | Note |
|---|---|---|
| 14017597961 | TIMEOUT >210 s | fully exercised; decode fixed, external 73 MB download remains the blocker |
| 14024826074 | COMPLETED 0.2 s / EVIDENCE_REQUIRED | `attach_fetched=0` — **transient HSDES throttling** this run (has 44 attachments); completed safely blocked |
| 14026151042 | COMPLETED 0.0 s / EVIDENCE_REQUIRED | transient throttling (has 9 attachments); safe blocked |
| 15017389020 | COMPLETED 0.0 s / EVIDENCE_REQUIRED | transient throttling; safe blocked |
| 16027986199 | COMPLETED 0.0 s / EVIDENCE_REQUIRED | transient throttling; safe blocked |
| 16028176139 | COMPLETED 0.1 s / EVIDENCE_REQUIRED | transient throttling (has 9 attachments); safe blocked |

The five instant completions are **confounded by transient HSDES throttling** from
many rapid test calls (a `get_article`/`list_attachments` error skips attachment
fetch → instant `EVIDENCE_REQUIRED`). They are **not** clean after-fix timings, but
they confirm the safety contract holds under backend errors: no fabricated owner,
no evidence-free confidence, `NOT_POSTED`. A clean re-validation needs a
non-throttled backend; the pilot is **not** repeatedly rerun (Phase K) because the
dominant remaining blocker is external.
