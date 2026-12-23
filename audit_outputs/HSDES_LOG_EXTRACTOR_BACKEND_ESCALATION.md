# HSDES / Log-Extractor Backend Escalation

_Prepared 2026-10-23 from measured, inspectable evidence only. No attachment
contents are included. No HSDES writes, no SSH, no secrets. Reproduction was
bounded (single HSD, few calls)._

## 1. Issue summary

For HSDs that carry a few very large attachments, the Single-HSD Analysis workflow
spends most of its time waiting on the HSDES binary endpoint. The endpoint
transfers the **entire** attachment (no HTTP Range support) and has a high
per-file time-to-first-byte (~16–20 s for 31–41 MB files), which the client cannot
reduce.

## 2. User impact

Analyses of large-attachment HSDs can exceed the bounded workflow budget even
after client-side remediation. In the live shadow pilot, 6 of 15 cases timed out;
the fully-diagnosed case (14017597961) is dominated by backend transfer latency.

## 3. Affected workflow

Single-HSD Analysis → attachment enumeration (fast) → **attachment download
(slow, backend-bound)** → decode. Posting is never reached (read-only).

## 4. Reproduction case

**HSD 14017597961** (read-only).

## 5. Attachment characteristics

| Field | Value |
|---|---|
| Attachment count | 17 |
| Tenant | `sighting_central` |
| Retrieval method | HSDES EQL enumeration + `GET /rest/binary/<id>` |
| Large attachments (names) | `core0_enabled_boot_efi.log`, `core0_enabled_boot_efi.csv`, `core1_enabled_tor_timeout.csv` |
| Reported sizes (EQL `document.size`) | **0 / not provided** |
| Actual sizes (measured) | 40,926,643 B; 31,546,115 B; 31,546,373 B |

(No attachment contents are included.)

## 6. Measurements

| Metric | Value |
|---|---|
| Serial attachment download (8 files, pre-fix) | ~69 s |
| Bounded-parallel download (conc 4, post-fix) | ~23 s |
| Full-transfer bytes (3 large files) | ~104 MB |
| Capped-transfer bytes (8 MB/file, post-fix) | 24 MB (−77%) |
| Per-file time (full) | 15.9 / 19.6 / 15.5 s |
| Per-file time (capped to 8 MB) | 15.9 / 19.6 / 15.5 s (**unchanged**) |
| Decode lines before ingestion cap | 289,154 (did not complete in budget) |
| Decode lines after 12 MB cap | 54,204 |
| Decode duration before / after | never completed / ~79 s |
| Total workflow | pre-fix TIMEOUT; post-fix decode completes, case still backend-transfer-bound |

**Key observation:** capping bytes reduced transfer **volume** 77% but **not**
per-file time — the time is backend time-to-first-byte, not transfer size.

## 7. Protocol findings (measured on `GET /rest/binary/<id>`)

| Property | Result |
|---|---|
| Range request (`Range: bytes=0-1048575`) | **HTTP 200** (full response; Range ignored) |
| `Accept-Ranges` header | **absent** |
| `Content-Range` header | **absent** |
| `Content-Length` header | **absent** (None) |
| Streaming (client `iter_content`) | works (client can stop early) |
| Time-to-first-byte | ~16–20 s for 31–41 MB files (dominant cost) |

## 8. Client-side fixes already applied (Phases 4–5)

- Bounded attachment concurrency (`NEXUS_ATTACHMENT_MAX_CONCURRENCY=4`).
- Total ingestion cap (`NEXUS_ATTACHMENT_MAX_TOTAL_BYTES=12 MB`).
- Per-file network cap via streaming early-close (`NEXUS_ATTACHMENT_MAX_FILE_BYTES=8 MB`).
- Partial-attachment marking (`[PARTIAL_ATTACHMENT]`).
- Attachment-enumeration state distinction (`SUCCESS` / `ENUMERATION_FAILED`).
- Explicit retrieval-failure vs no-attachments vs no-evidence states.
- Global timeout **not** increased; no SSH fallback.

## 9. Remaining backend limitation

| Area | Status |
|---|---|
| Serial / unbounded client download | **CLIENT_RESOLVED** |
| Unbounded decode of oversized logs | **CLIENT_RESOLVED** |
| Bytes/memory per large file | **CLIENT_RESOLVED** (capped) |
| Enumeration-failure masquerading as zero | **CLIENT_RESOLVED** |
| Per-file transfer **time** (TTFB, no Range) | **BACKEND_REQUIRED** |
| Reliable size metadata before transfer | **BACKEND_REQUIRED** |

## 10. Requested backend capabilities (evidence-supported)

- Server-side **HTTP Range** support (return `206` + `Content-Range` for ranged
  requests).
- Reliable **`Content-Length`** / size metadata available before/with transfer.
- Server-side **time-window** and/or **file-name filtering** so only relevant log
  regions/files are transferred.
- **Archive entry selection** before full download (for zip bundles).
- Lower **time-to-first-byte** for the initial response.
- Explicit **throttling / rate-limit** status (e.g. `429` with `Retry-After`).
- Stable, explicit **attachment-enumeration error** signaling (so throttling is
  distinguishable from an empty set).

(No specific backend architecture is mandated.)

## 11. Safety and reproducibility

- No HSDES writes, no SSH, no secret output, no attachment contents exposed.
- Reproduction bounded to one HSD and a small number of read-only calls.

## 12. Acceptance criteria for backend revalidation (measurable)

- A ranged request returns **206** with `Content-Range` where Range is supported.
- Reported size is available **before** transfer.
- Capped/partial retrieval **reduces network bytes** for large files.
- The large-file workflow **completes within the approved retrieval budget**.
- Throttling is **distinguishable** from zero attachments.
- Partial retrieval is **explicitly reported** as partial.

(No SLA is invented; these are pass/fail checks.)
