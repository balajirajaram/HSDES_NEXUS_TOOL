# Large-Attachment Download Analysis (Phase 5 A–C)

_Measured 2026-10-23 against the live HSDES binary endpoint for HSD 14017597961.
No RCA/ownership/confidence/timeline/KB/MCP/Golden behavior was changed to
produce this analysis._

## Phase A — current download implementation (verified from code)

| Function | Network API | Response mode | Whole file transferred? | Content-Length? | Streaming? | Range proven? | per-file cap | total cap | cap applied |
|---|---|---|---|---|---|---|---|---|---|
| `HSDESClient._kerberos_bytes` ([app/hsdes_client.py](app/hsdes_client.py#L433)) | `requests.get(url).content` | **full buffer** | **YES** | no | not used | no | none (raw) | none | — |
| `HSDESClient.download_binary` (httpx path) ([app/hsdes_client.py](app/hsdes_client.py#L445)) | `httpx cx.get(url).content` | **full buffer** | **YES** | no | not used | no | none (raw) | none | — |
| `HSDESClient._bytes_to_text` ([app/hsdes_client.py](app/hsdes_client.py#L456)) | — | — | — | — | — | — | **8 MB** (`max_bytes`) | — | **local, after download** |
| `HSDESClient.fetch_attachment_text` ([app/hsdes_client.py](app/hsdes_client.py#L500)) | — | — | — | — | — | — | 8 MB/file | **12 MB** (`NEXUS_ATTACHMENT_MAX_TOTAL_BYTES`) | **local, after download** |

**Answer:** NEXUS currently downloads the **entire** attachment (`.content`), then
truncates **locally**. Both caps (8 MB per file, 12 MB total) are applied after the
full bytes are already transferred.

## Phase B — measured bytes (HSD 14017597961, `core0_enabled_boot_efi.log`)

- Reported/advertised size: not provided by the backend (`Content-Length: None`,
  EQL `size` field = `0`).
- Full streamed read: **40,926,643 bytes in 19,681 ms**.
- Capped streamed read (stop at 8 MB): **8,051,061 bytes in 18,945 ms**.
- Bytes avoided by early-close: **32,875,582** (−80%).
- Time saved by early-close: **736 ms** (−3.7%).
- Phase 4 confirmed `download_binary` returned the **full** 40,926,643 bytes.

**Conclusion:** NEXUS downloads 31–41 MB and truncates locally. Streaming
early-close **does** reduce bytes read into the app (−32.9 MB), but the per-file
wall time is dominated by **server time-to-first-byte (~19 s)**, not transfer
volume — capping saves <1 s.

## Phase C — transfer capability + chosen strategy

| Capability | Result | Evidence |
|---|---|---|
| HTTP Range / server partial | **NOT supported** | `Range: bytes=0-1048575` → HTTP **200** (not 206); no `Accept-Ranges`/`Content-Range` |
| Streaming response | **supported** | `requests stream=True` + `iter_content` reads incrementally |
| Client cancellation at byte cap | **supported** (bytes) | early `break` + `close()` read 8 MB of a 40 MB file |
| Content-Length before download | **NOT available** | `Content-Length: None` |

**Network TIME: `EXTERNAL_BACKEND_LIMITATION`** — no Range, and TTFB (~19 s)
dominates, so bounded transfer cannot reduce wall time. Per the Phase 5 rule, no
fake time-optimization is implemented.

**Network BYTES / memory: bounded is achievable** — chosen strategy = **streaming
response with client cancellation at a per-file byte cap** (option 2). This bounds
bytes read into memory (40.9 MB → ≤ cap) and enables honest `PARTIAL_ATTACHMENT`
semantics; it is reported as a memory/transfer-bytes bound, **not** a network-time
improvement.

## Phase H — after Phase 5 (measured, HSD 14017597961, 3 large files)

`NEXUS_ATTACHMENT_MAX_FILE_BYTES = 8 MB` (streaming stop-at-cap):

| File | Before (Phase 4) | After (Phase 5) | Partial |
|---|---|---|---|
| core0_enabled_boot_efi.csv | 31,546,115 B / 15.9 s | **8,000,000 B** / 15.9 s | YES |
| core0_enabled_boot_efi.log | 40,926,643 B / 19.6 s | **8,000,000 B** / 19.6 s | YES |
| core1_enabled_tor_timeout.csv | 31,546,373 B / 15.5 s | **8,000,000 B** / 15.5 s | YES |
| **total bytes** | **~104 MB** | **24 MB (−77%)** | — |

- **Network bytes: reduced ~77%** across the three large files (and per-file memory
  from 31-41 MB to 8 MB).
- **Network time: unchanged** (per-file 15.5-19.6 s identical) → confirms
  `EXTERNAL_BACKEND_LIMITATION` (TTFB dominates; byte-cap cannot reduce it).
- All three correctly marked `PARTIAL_ATTACHMENT`.
- `enumeration_state = SUCCESS`, 17 attachments (enumeration intact).

## Phase L — decision

**`EXTERNAL_LARGE_ATTACHMENT_BLOCKER`.** Phase 5 bounds transfer **bytes** and
memory and makes partial retrieval honest, but the per-file **wall time** remains
external-backend-bound (no Range, TTFB ~16-20 s). Local analysis was already
bounded in Phase 4 (decode 54 K lines). Therefore: **do not rerun the 15-case
pilot** and do not hammer HSDES. Live rerun = **NO**.

