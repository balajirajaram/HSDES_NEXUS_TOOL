# NEXUS Retrieval Call Inventory

Date: 2026-10-26 · Scope: every HSDES retrieval path. Resilience primitives are
feature-flagged (`NEXUS_ENABLE_RETRIEVAL_CACHE`, default OFF) and additive; no live
call path was rewired in this phase, so legacy behavior is unchanged.

| Retrieval | Function | Module | Frequency | Duplicate-call risk | Timeout | Existing cache | Retry | Failure state |
|-----------|----------|--------|-----------|---------------------|---------|----------------|-------|---------------|
| Article (get_article) | `get_article` | app/hsdes_client.py | 1+/HSD (also `_article_meta`) | Yes — analyze + meta can both fetch | 45 s | none | none | `{error, vpn_offline}` |
| Article meta | `_article_meta` | app/hsdes_client.py | writes-only path | Yes (re-reads article) | 45 s | none | none | defaults |
| Comments | parsed from article `comments` field | app/hsdes_client.py | with article | Low (inline) | 45 s | none | none | empty list |
| Attachment enumeration | `list_attachments` | app/hsdes_client.py | 1/HSD | Low | 45 s | none | none | `enumeration_state` ENUMERATION_FAILED/CLIENT_DISABLED |
| Attachment download | `download_binary` | app/hsdes_client.py | per attachment | Low | stream cap | none | none | DOWNLOAD_FAILED / `[PARTIAL_ATTACHMENT]` |
| Attachment text (bulk) | `fetch_attachment_text` | app/hsdes_client.py | per HSD (bounded 4 conc) | Low | per-file + total caps | none | none | partial marking |
| Similar search | `search_similar` | app/hsdes_client.py | optional | Low | 45 s | none | none | empty list |
| Saved query results | `get_query_results` | app/hsdes_client.py | 1/batch | Low | 45 s | none | none | empty list |
| Query records | `get_query_records` | app/hsdes_client.py | 1/batch | Low | 45 s | none | none | empty list |
| Log Extractor | external cluster log retrieval | app/log_extractor* | per HSD (optional) | Low | configured | none | none | retrieval-failed state |

## Observations
- Highest duplicate-call risk is the article read (`get_article` + `_article_meta` on
  write paths, and potential analyze + router). The new `RequestDeduplicator` collapses
  repeated same-key reads within one run to a single retrieval.
- No existing read path has a cache; the new `RetrievalCache` is opt-in and bounded.
- Throttling was previously indistinguishable from auth failure on article reads; the new
  `classify_retrieval` separates 429/503/Retry-After throttling from genuine 401/403.
- The circuit breaker opens only on sustained *transient* backend failure, never on auth
  denial, so it will not mask a real credential problem.
