# NEXUS Saved-Query Parity Report (Batch 1)

Evidence file: `NEXUS_QUERY_CONTRACT_RESULTS.csv`. Unique queries only; 16022833305 was processed once.

## Paging contract (live)

- HSDES REST `start_at` is **1-based**. The old client started at 0, which overlapped one row per page (Q3: 32 fetched for 31 rows).
- New contract: request N+1 starts at `1 + rows_consumed`. A duplicate id, a `row_num` gap, a changed `total` or a final count that differs from `total` is a `PAGING_CONTRACT_VIOLATION`, not something deduplication hides.
- Retries: at most 2 per page, exponential backoff capped at 8 s, Retry-After honoured up to 60 s. No request longer than 45 s was used.
- Id-only projection (`fields=id`) works on the REST query endpoint.

## Results

| Query | REST (strict, 5-row pages) | Official HSDES MCP | Geni HSDTool | Verdict |
|---|---|---|---|---|
| 16022833305 | COMPLETE: 31 raw, 31 unique, 7 pages, total 31, 0 violations | COMPLETE: total 31, same 31 ids | not retried | **VERIFIED by two independent transports (count and id set equal)** |
| 16026853717 | page 1 returned; **total reported 99,048**; page 2 timed out 3 times | timed out (1 attempt) | returned 4 ids | **UNRESOLVED.** The Geni answer of 4 is wrong. The population is about 99k rows. |
| 16027811005 | page 1 timed out 3 times | not attempted | returned 0 | **UNVERIFIED_ZERO** |
| 14012297882 | page 1 timed out 3 times | EQL timed out (1 attempt) | returned 0 | **Zero is contradicted**: see below |

### Q4 cannot be empty

The stored definitions (retrieved through the approved HSDES scope tool) show that Q3's condition is Q4's condition plus two extra restrictions (a platform match and an open-status match). Every Q3 row therefore also satisfies Q4. Q3 has 31 rows, so Q4 has at least 31. The Geni "0" is a false empty.

### Why Geni is not accepted as a transport of record

It returned 4 for a 99,048-row query, failed once on a query known to have 31, and returned 0 for a query proven to have at least 31 rows.

## Query metadata

Stored definitions (tenant, subject, scope WHERE, select fields) were retrieved for all four queries with the approved HSDES scope tool and are kept in the local data root, not in Git. Owner, active/disabled state, shared-to-community state and last-used/version marker: **no approved API was found**, so these are external blockers (see `NEXUS_BATCH1_EXTERNAL_BLOCKERS.csv`). No endpoint was invented.

## Operator exports needed

For each of 16026853717, 16027811005 and 14012297882:

1. In the HSDES UI open the saved query and export all rows as UTF-8 CSV with columns `id,status,tenant,subject`.
2. Save it as `imports/hsdes_queries/<query_id>.csv`.
3. Validate: `python tools/import_query_export.py --query-id <query_id> --csv imports/hsdes_queries/<query_id>.csv --out imports/hsdes_queries/validated`

A header-only export is accepted as a confirmed zero. Anything else is validated for duplicate and malformed ids.

## Next (Batch 2)

For the 99k-row Q1 and the unresolved Q2/Q4, replace offset paging with keyset paging over the unchanged scope (`id GREATER_THAN <last id>` ordered by id, id-only, 100 rows), executed through the approved EQL path. That preserves the query's semantics and avoids deep offsets, which is where REST page 2 times out.
