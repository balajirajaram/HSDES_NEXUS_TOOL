# Trusted HSD Learning Report (Phase 8)

_Generated 2026-10-23. Read-only learning/audit. No NEXUS code changed, no KB
promotion, no writes/SSH. Historical claim != truth; evidence determines trust._

## 1. What the 23 seed HSDs actually are

All are **`escape_analysis`** tickets (BIOS / platform / RAS validation debug), not
classic MCA hardware-sighting RCA tickets. 20 of 23 carry **no decoded MCA machine
evidence** (12 had `NO_ATTACHMENTS_FOUND`; 7 did not complete retrieval). Only **3**
produced decoded MCA machine evidence with an owner, and **1** produced partial
evidence without an owner.

## 2. Domain learning (evidence-supported only)

- **Memory (Batch 1, 4 HSDs):** all `escape_analysis` BIOS/memory-training issues
  (DIMM training failure, 2DPC memory speed, TrainingStepDone mismatch) with **no
  attachments** → domain knowledge (BIOS/memory-training), not hardware-MCA RCA.
  NEXUS correctly `RCA_BLOCKED`.
- **RAS (Batch 2):** the richest batch — 2 real MCA reconstructions
  (`14028673943` memory-channel bank 20 / MCACOD 0x0090; `14028674018` Core/IFU /
  0x0134), 1 blocked, 1 partial. This is where machine evidence actually exists.
- **RAS/CXL/Reset (Batch 3):** 1 MCA reconstruction (`14028674006` Core/IFU /
  0x040A); 3 blocked.
- **Power/Security (Batch 4):** 4 blocked (no machine evidence).
- **Security/Multi-socket/CXL-mem/Manageability (Batch 5):** 1 decode-stall, 3
  auth-throttle → incomplete.
- **Manageability (Batch 6):** 3 auth-throttle → incomplete.

## 3. Cross-case patterns (grouped by evidence, not title)

- **Dominant pattern:** `escape_analysis` tickets usually lack attached machine
  logs, so independent hardware RCA is correctly **blocked** — the technical content
  lives in comments (BIOS/config), i.e. these are validation/BIOS escapes, not MCA
  sightings. → they belong in **domain knowledge**, not RCA training.
- **MCA sub-group (3):** two Core/IFU MCAs (0x040A, 0x0134) and one memory-channel
  MCA (0x0090). Repeated Core/IFU instruction-fetch MCACODs across two cases.
- **Normalization collision:** any decoded owner string containing `Uncore`
  (e.g. `DDR_MCCHAN7 (Memory (Uncore))`) is at risk of being mapped to family
  `core` by substring match — see defect D1.

## 4. Proven NEXUS defects (grouped by first wrong stage; NOT implemented)

- **D1 · NORMALIZATION** (`14028673943`): Memory owner `DDR_MCCHAN7 (Memory
  (Uncore))` → family `core` because `"core"` is a substring of `"unCORE"`.
  Reproducible (same class as the prior Punit→core fix). **FIXED in Phase 9**:
  owner-family normalizer now uses word-boundary token matching (`\bcore\b` does
  not match `uncore`); 943 now normalizes to `memory (uncore)`. Benchmark unchanged
  (0 golden cases affected).
- **D2 · ANALYSIS (decode bounding)** (`14028673965`): decode ran ~1201 CPU-s over
  ~28 min; the async soft timeout was starved by the GIL and could not bound it.
  Fix: hard process-level timeout for decode.
- **D3 · RETRIEVAL (external backend)** (6 HSDs): sustained load produced
  consecutive `get_article` auth failures (transient throttling). Already filed in
  the Phase 6 backend escalation. Fix: paced retrieval + explicit 429/Retry-After.

## 5. Contradictions (historical vs independent evidence)

- None established as a hard historical-vs-evidence contradiction. For the 20
  non-MCA cases, the historical content is BIOS/platform engineering (not an MCA
  hardware claim), so there is nothing to contradict at the hardware-RCA level.
- The only internal conflict is D1 (NEXUS memory-vs-core normalization), which is a
  NEXUS defect, not a historical contradiction.

## 6. KB disposition (no automatic promotion)

- Tier B (3): **guidance only** — candidate, requires explicit approval.
- Tier E (1): negative/partial knowledge only.
- Tier F (12): **domain knowledge only** (BIOS/platform validation).
- Tier A (0): none eligible for validated root-cause recall.
- Incomplete (7): retry/backend queue; not tiered, not promoted.

## 7. Human-review queue

See `domain_review_queue.csv`: the normalization-defect case (`14028673943`), the
partial case (`14028674027`), and the 7 incomplete-retrieval cases, each with a
precise technical question and suggested reviewer (ticket assignee / domain owner).

## 8. Verdict

Phase 8 is a **learning + audit** pass. No production readiness is claimed. The
actionable, evidence-supported output is the **D1 normalization defect** (general,
reproducible) plus the domain knowledge that these `escape_analysis` tickets are
largely non-MCA. Implementation is deferred to a later phase.
