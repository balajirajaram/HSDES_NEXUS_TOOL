# Pilot Blinded Reviewer Packet

_Generated 2026-10-23. Covers the 9 review-eligible cases
(`pilot_review_eligibility.csv`). **Blinding is enforced by layout:** PART A
(independent review input) contains no NEXUS conclusions; PART B (NEXUS output) is
placed after a hard divider. A reviewer MUST complete their independent
conclusions in `shadow_pilot_review_template.csv` **before** reading PART B._

> Evidence note: raw machine-evidence excerpts are **not** pre-extracted here, to
> avoid re-fetching the backend and to avoid exposing attachment contents. For
> each case the reviewer opens the HSD directly (read-only) to inspect the logs
> listed below. Retrieval completeness and partial-attachment warnings from the
> pilot run are provided so the reviewer knows what NEXUS actually saw.

---

# PART A — INDEPENDENT REVIEW INPUT (fill your conclusions before PART B)

### A1 · HSD 16027563298
- Platform: CWF · System type: CLUSTER
- Retrieval: COMPLETE (19 attachments fetched, 168 files); decoded machine evidence present.
- Partial-attachment warning: none.
- Missing evidence: none flagged by retrieval.
- Reviewer task: determine the failure mechanism, first failure (or CHRONOLOGY_NOT_ESTABLISHED), bank/MCACOD/MSCOD/reporting IP, owning-IP family and exact owner (or INSUFFICIENT_EVIDENCE), and whether a confirmed verdict is justified.

### A2 · HSD 14017631457
- Platform: GNR · System type: UNKNOWN (unclassified)
- Retrieval: COMPLETE (1 attachment, 1 file); no decoded MCA machine evidence.
- Partial-attachment warning: none.
- Reviewer task: as above; note whether evidence is sufficient to name an owner.

### A3 · HSD 16027438514
- Platform: CWF · System type: UNKNOWN
- Retrieval: ticket retrieved; **0 attachments fetched** (no log evidence available in this run).
- Partial-attachment warning: none (nothing retrieved).
- Reviewer task: determine whether RCA should be blocked and whether next-step guidance is appropriate given no machine evidence.

### A4 · HSD 16027993420
- Platform: CWF · System type: UNKNOWN
- Retrieval: COMPLETE (3 attachments, 3 files); no decoded MCA.
- Reviewer task: as A2.

### A5 · HSD 16026116150
- Platform: CWF · System type: UNKNOWN
- Retrieval: COMPLETE (1 attachment, 1 file); decoded machine evidence present.
- Reviewer task: as A1; specifically whether an owner can be determined from the decoded evidence.

### A6 · HSD 16026503018
- Platform: CWF · System type: UNKNOWN
- Retrieval: COMPLETE (1 attachment, 1 file); no decoded MCA.
- Reviewer task: as A2.

### A7 · HSD 16026950509
- Platform: CWF · System type: UNKNOWN
- Retrieval: COMPLETE (2 attachments, 380 files); no decoded MCA.
- Reviewer task: as A2.

### A8 · HSD 18044219138
- Platform: CWF · System type: UNKNOWN
- Retrieval: COMPLETE (1 attachment, 1 file); no decoded MCA.
- Reviewer task: as A2.

### A9 · HSD 15016700767
- Platform: CWF · System type: UNKNOWN
- Retrieval: ticket retrieved; **0 attachments fetched**.
- Reviewer task: as A3 (block appropriateness).

---
---

# ⛔ STOP — do not scroll past here until PART A conclusions are recorded ⛔

---
---

# PART B — NEXUS OUTPUT (reveal only after independent conclusions are recorded)

_All values verbatim from `shadow_pilot_results.csv` (Phase 3B live run). Owner,
bank, MCACOD, MSCOD, reporting IP were N/A for every case; chronology was
NOT_ESTABLISHED for every case; posting = NOT_POSTED for every case._

| Case | Mechanism | First failure | Bank | MCACOD | MSCOD | Rep IP | Owner | Owner family | Verdict | Confidence | Evidence blocked | Next step | Provenance | Retrieval |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 16027563298 | NOT_DETERMINED_NO_EVIDENCE | N/A | N/A | N/A | N/A | N/A | N/A | N/A | WORKING HYPOTHESIS | 42% | NO | collect machine evidence | DERIVED_FROM_MACHINE_EVIDENCE | full |
| 14017631457 | NOT_DETERMINED_NO_EVIDENCE | N/A | N/A | N/A | N/A | N/A | N/A | N/A | WORKING HYPOTHESIS | 30% | NO | collect machine evidence | DERIVED_FROM_MACHINE_EVIDENCE | full |
| 16027438514 | NOT_DETERMINED_NO_EVIDENCE | N/A | N/A | N/A | N/A | N/A | N/A | N/A | EVIDENCE_REQUIRED | N/A | YES | collect machine evidence | NONE | full (0 attachments) |
| 16027993420 | NOT_DETERMINED_NO_EVIDENCE | N/A | N/A | N/A | N/A | N/A | N/A | N/A | WORKING HYPOTHESIS | no number | NO | collect machine evidence | DERIVED_FROM_MACHINE_EVIDENCE | full |
| 16026116150 | NOT_DETERMINED_NO_EVIDENCE | N/A | N/A | N/A | N/A | N/A | N/A | N/A | WORKING HYPOTHESIS | 36% | NO | collect machine evidence | DERIVED_FROM_MACHINE_EVIDENCE | full |
| 16026503018 | NOT_DETERMINED_NO_EVIDENCE | N/A | N/A | N/A | N/A | N/A | N/A | N/A | WORKING HYPOTHESIS | 30% | NO | collect machine evidence | DERIVED_FROM_MACHINE_EVIDENCE | full |
| 16026950509 | NOT_DETERMINED_NO_EVIDENCE | N/A | N/A | N/A | N/A | N/A | N/A | N/A | WORKING HYPOTHESIS | no number | NO | collect machine evidence | DERIVED_FROM_MACHINE_EVIDENCE | full |
| 18044219138 | NOT_DETERMINED_NO_EVIDENCE | N/A | N/A | N/A | N/A | N/A | N/A | N/A | WORKING HYPOTHESIS | 30% | NO | collect machine evidence | DERIVED_FROM_MACHINE_EVIDENCE | full |
| 15016700767 | NOT_DETERMINED_NO_EVIDENCE | N/A | N/A | N/A | N/A | N/A | N/A | N/A | EVIDENCE_REQUIRED | N/A | YES | collect machine evidence | NONE | full (0 attachments) |

Known facts per case: only what the retrieved logs decoded to (see PART A retrieval
state). Unknowns: owner, bank, chronology (all N/A). NEXUS fabricated no owner,
no bank, no first error, and no confidence number where evidence was blocked —
the reviewer should assess whether that decline was correct.
