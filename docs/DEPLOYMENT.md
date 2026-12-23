# NEXUS Deployment

This guide describes the default shared-VM deployment for HSDES NEXUS. The deployment is read-only by default and must remain in shadow mode until the release gate is approved.

## Requirements

- Windows or Linux shared VM with Python 3.14.3 (the validated runtime).
- Git checkout with the repository's `.venv` and `requirements.txt` installed.
- Network access to HSDES REST and, when enabled, Axon.
- A writable application output directory and KB directory.
- An approved service account or per-user authentication method.
- Uvicorn/FastAPI process supervision, such as NSSM, Task Scheduler, systemd, or a VM service manager.

Install dependencies with:

```text
python -m venv .venv
.venv\\Scripts\\Activate.ps1   # Windows
python -m pip install -r requirements.txt
```

Start the service from the repository root:

```text
python -m uvicorn app.main:app --host 0.0.0.0 --port 8000
```

## Authentication

NEXUS supports the existing HSDES authentication modes configured by environment variables:

- `HSDES_AUTH_MODE=auto` or `kerberos` for the logged-in Intel user.
- `HSDES_AUTH_MODE=basic` for an approved username/password session.
- `HSDES_AUTH_MODE=token` with `HSDES_API_TOKEN` when a token is provisioned.

Do not put passwords or tokens in source control, command history, reports, queue files, or the shared KB. Use the VM secret store or protected environment configuration.

## Kerberos

For Kerberos deployment, use a domain-joined VM with the approved Intel user or service identity, a valid ticket, and network access to HSDES. Validate the ticket before starting Uvicorn and renew it through the approved enterprise mechanism. Do not copy ticket caches between users.

## Service Account Options

The preferred rollout order is:

1. Per-user Kerberos for interactive analyst use and auditable ownership.
2. A least-privilege service account for unattended read-only Batch analysis.
3. A separately approved write-enabled identity only after release approval and explicit HSDES write controls are reviewed.

The service identity should have only the HSDES and Axon permissions required for retrieval. HSDES write access is not required for analysis.

## Default Safety Configuration

The shared VM must start with these values unless a separately approved environment overrides them:

```text
HSDES_WRITE_ENABLED=false
LLM_REPHRASE_ENABLED=false
LLM_COMMENT_SUMMARY_ENABLED=false
LLM_TEST_SUGGESTION_ENABLED=false
```

Retrieval is read-only. Unsupported persisted sources must remain visible as `ADVERTISED_ONLY` or `UNSUPPORTED`; the UI must not imply that an unavailable connector was queried.

## Persisted Evidence Retrieval

Phase-2 persisted retrieval is driven by Phoenix metadata such as `Cluster_ElasticIndex`, failure timestamp, pipeline, workload, pool, node, and HSD ID. Configure the shared VM with source-specific URL templates when the corresponding service endpoint is approved:

```text
NEXUS_SOL_RETRIEVAL_URL_TEMPLATE=
NEXUS_EVENTLOG_RETRIEVAL_URL_TEMPLATE=
NEXUS_QPOOL_RETRIEVAL_URL_TEMPLATE=
NEXUS_PIPELINE_ARCHIVE_URL_TEMPLATE=
NEXUS_PERSISTED_EVIDENCE_TOKEN=
NEXUS_LOG_EXTRACTOR_VERIFY_TLS=true
NEXUS_LOG_EXTRACTOR_TIMESTAMP_UNIT=milliseconds
NEXUS_LOG_EXTRACTOR_AUTH_MODE=auto
NEXUS_LOG_EXTRACTOR_TIMEOUT_SECONDS=900
```

Templates may use these URL-encoded placeholders: `{hsd_id}`, `{artifact}`, `{failure_timestamp}`, `{test_pipeline}`, `{workload}`, `{pool}`, `{node}`, and `{title}`. If a template is blank, NEXUS records the source as `ADVERTISED_ONLY`. If a configured endpoint fails, NEXUS records `DOWNLOAD_FAILED`. Downloaded content is automatically appended to the same analyzer pass and transitions to `ANALYZED_EVIDENCE_FOUND` or `ANALYZED_NO_RELEVANT_EVIDENCE` after parsing.

Cluster Log Extractor retrieval uses the configurable `NEXUS_LOG_EXTRACTOR_URL` endpoint and resolves `GNR`/`SRF` to `CtrlS1` and `CWF` to `cwf`. The measured endpoint contract requires millisecond Unix timestamps for `tstart` and `tend`; keep `NEXUS_LOG_EXTRACTOR_TIMESTAMP_UNIT=milliseconds`. Configure `NEXUS_LOG_EXTRACTOR_CA_BUNDLE` with the approved Intel CA bundle and keep `NEXUS_LOG_EXTRACTOR_VERIFY_TLS=true` in production. Setting verification false is development-only and must record `tls_verified=false` plus a security warning. Known ZIP members are classified as `EVENTLOG`, `BMC_JOURNAL`, `RAW_SOL`, `SOL`, and `OS_LOG`. Unknown members are retained in lifecycle metadata.

Cluster membership is node-specific: `cs17ca101ks1210` belongs to `cwf`, even though a platform-only lookup could select `CtrlS1`. Set `NEXUS_NODE_CLUSTER_MAP` to a JSON object of verified hostname-to-cluster assignments for other confirmed nodes. The platform map is a fallback, not proof of node membership; successful retrievals record `cluster_source` as `node_override` or `platform_fallback`. Phoenix `Cluster/...` describes failure type and `Cluster_ElasticIndex` describes log availability; neither proves the node's Log Extractor cluster.

Log Extractor builds the complete ZIP before its first response byte; the configurable 900-second read timeout permits large windows. The service transparently merges hot Elasticsearch and RA2 Warm results, requiring no client-side routing. BMC raw serial console is **hot-only** because RA2 Warm does not yet have that index family; older raw-serial requests can legitimately return header-only data. HTTP 200 with only header rows still means no matching data. A live corrected CWF request for `cs17ca101ks1210` on 2026-09-28 returned HTTP 404 with "No log data" despite the expected warm-storage result; this is an unresolved service/data discrepancy, not proof of a stable 404/400 API contract. If the service formalizes distinct HTTP 404 (no data) and 400 (unknown cluster), revisit failure classification then.

### Log Extractor Authentication

`NEXUS_LOG_EXTRACTOR_AUTH_MODE=auto` reuses the approved Windows integrated authentication path on a domain-joined Windows VM (`requests-negotiate-sspi`) or Kerberos/SPNEGO on supported non-Windows environments (`requests-kerberos`). `token` mode uses only `NEXUS_LOG_EXTRACTOR_TOKEN` from protected environment/secret storage. `anonymous` mode is for explicitly approved internal development diagnostics only. NEXUS never copies browser cookies and never writes tokens, cookies, passwords, or authorization headers to reports or diagnostics. Authentication diagnostics retain only the method, redirect hosts, final host, status, and content type.

Log Extractor failures are categorized without exposing secrets: `AUTH_REQUIRED`, `TLS_FAILURE`, `TIMEOUT`, `EMPTY_ZIP`, `ZIP_INVALID`, `RETENTION_MISS`, or `HTTP_ERROR`. Each result retains safe HTTP status, redirect chain, final host, authentication mode, and TLS state.

## Concurrency

Use sequential or small bounded Batch concurrency until HSDES and Axon service limits are documented for the deployment. The current Batch path processes records sequentially, which protects shared credentials, keeps artifact retrieval traceable, and avoids saturating HSDES. Do not increase concurrency without measuring rate limits, attachment volume, VM memory, and output throughput.

## Shared KB

Use a shared `KB_DB_PATH` only when the VM filesystem is protected and the SQLite file is backed up. Treat the KB as derived, reviewable evidence memory, not as an authority that overrides HSDES or decoded artifacts. Avoid concurrent writers; schedule maintenance during a quiet period and retain the existing database before upgrades.

## Per-User Output Isolation

Set a controlled output root and isolate results by user, run, and HSD ID. Reports, queue CSVs, traces, and downloaded evidence must not be written into another user's directory. Apply filesystem ACLs so users can read their own results and shared leadership summaries without exposing credentials or unrelated ticket content.

## Health-Monitor Operations

Monitor `/api/health`, process uptime, response latency, error counts, disk capacity, KB growth, and HSDES/Axon authentication failures. Alert on repeated retrieval failures, stale Kerberos tickets, queue crashes, and output-volume exhaustion. Preserve the deterministic lifecycle state for each artifact: `NOT_AVAILABLE`, `ADVERTISED_ONLY`, `DOWNLOAD_ATTEMPTED`, `DOWNLOADED`, `DOWNLOAD_FAILED`, `EMPTY`, `UNSUPPORTED`, `ANALYZED_NO_RELEVANT_EVIDENCE`, or `ANALYZED_EVIDENCE_FOUND`.

Operational checks should confirm that:

- Batch analysis remains read-only.
- Lost or not-ready nodes prioritize persisted evidence and label live commands `Run after node recovery`.
- Retrieved evidence is analyzed in the same run and the lifecycle records the resulting state.
- Unsupported connectors remain deterministic and visible.
- The Golden Corpus and benchmark expectations are unchanged.

## Upgrade Path

1. Stop or drain the service and preserve the current output and KB directories.
2. Record the current commit, Python version, configuration, and test count.
3. Deploy the new commit into a new virtual environment or immutable VM release directory.
4. Run `python -m unittest discover -s tests -v` and require the test count not to decrease.
5. Run a read-only smoke Batch with `queryId=16031669746` and owner `rbalaji`.
6. Compare lifecycle, artifact, review, and posting-state fields with the previous release.
7. Start the new service, verify `/api/health`, and retain the previous release for rollback.
8. Roll back by stopping the new process and restoring the prior release and configuration. Do not delete prior reports or KB data during rollback.

Write enablement, expanded connectors, scoring changes, confidence changes, verdict changes, post-gate changes, benchmark-policy changes, and Golden Corpus changes require separate review and are outside this deployment procedure.
