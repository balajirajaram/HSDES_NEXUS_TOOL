# NEXUS AI Adoption Summary

**Audience:** Jacqueline Zager and leadership review  
**Scope:** Cluster triage, HSD evidence investigation, and RAS validation workflows  
**Evidence basis:** NEXUS Golden Corpus, verified regression metrics, and validated HSD case investigations

## Executive Summary

### Problem

Cluster triage requires engineers to combine HSD descriptions, comments, serial logs, PythonSV output, MCA registers, crashdumps, BMC events, workload context, specifications, and prior sightings. The work is high volume and the evidence is distributed across systems and formats. Manual investigation repeatedly consumes time on log normalization, ownership mapping, chronology reconstruction, and deciding what evidence is still missing before an RCA can be trusted.

### AI-enabled solution

NEXUS is an evidence-grounded triage system in which deterministic decoders and evidence rules decide the machine facts, while bounded AI capabilities improve readability only. The workflow combines:

- **NEXUS RCA Engine:** decodes MCA, BIOS, POST, boot flow, ownership, provenance, and evidence completeness.
- **AutoHSD:** supports node-level collection and controlled before/after triage workflows.
- **Evidence Reviewer:** independently audits a completed report for supported, unsupported, and contradicting claims.
- **Falsification Layer:** states what evidence would disprove the leading hypothesis and identifies untested checks.
- **Cross-Run Correlation:** compares failure addresses, channels, first-error sources, and persistence after intervention.
- **Injection-Aware RCA:** distinguishes expected injected signatures from unexpected RAS recovery deviations.
- **Batch and Bulk Triage:** processes saved-query populations with owner filtering, review queues, evidence-blocked status, and structured collection plans.

### Business value

NEXUS makes investigations more repeatable and reviewable. It reduces the amount of manual evidence sorting required before an engineer can make a routing or collection decision. It does not replace engineering confirmation: weak, contradictory, or evidence-missing cases remain explicitly marked for review.

## Leadership Table

| AI Tool | Activity | Manual Process Before | AI-Assisted Process | Business Impact |
|---|---|---|---|---|
| NEXUS RCA Engine | Decode and structure HSD evidence | Read multiple logs and manually map MCA fields to likely ownership | Deterministic MCA/BIOS/POST decoding, ownership ladder, chronology, and missing-evidence report | Faster first-pass triage and consistent evidence presentation |
| Batch Analysis | Process selected HSD IDs | Analyze tickets one by one and track results manually | Server-side query/article/CSV normalization, owner filtering, streamed results | More tickets screened per investigation session |
| Bulk Query Analysis | Review saved-query populations | Export, normalize, analyze, and create a review spreadsheet manually | Read-only bulk analysis with review queue, contradiction categories, injection fields, and evidence status | Better population-level prioritization without HSDES writes |
| AutoHSD | Collect node evidence and compare before/after state | Manually select collection commands and reconstruct before/after evidence | Failure-profile collection, read-only command audit, and controlled triage workflow | Less collection planning churn; safer repeatable evidence gathering |
| Evidence Reviewer | Challenge completed RCA | Second engineer rereads the entire report manually | Independent report-only review of supported claims, unsupported claims, contradictions, missing validation, and confidence | Earlier detection of overclaiming and evidence gaps |
| Falsification Testing | Challenge the leading hypothesis | Alternatives are listed but disproof criteria are often implicit | Rule-driven prediction, test status, disproof condition, and collection command | More testable conclusions and fewer narrative-only RCAs |
| Injection Awareness | Separate injected behavior from product failure | Engineers manually correlate injection setup with observed failure | Detects APEI EINJ/fisher, expected recovery, deviation, and same-run address requirements | Prevents injection artifacts from being mistaken for root cause |
| Cross-Run Correlation | Compare repeated failures | Manually compare addresses, channels, interventions, and runs | Detects same-channel/different-address recurrence, common first-error source, multi-bank propagation, and post-intervention persistence | Stronger hardware-versus-test-artifact discrimination |

## Verified Metrics

| Metric | Verified result | Why it matters | Engineering impact |
|---|---:|---|---|
| Automated regression tests | **175** verified in the benchmark validation baseline | Confirms the integrated behavior is covered beyond isolated demos | Reduces regression risk while the workflow expands |
| Bank accuracy | **100%** on the labeled bank subset | Bank-to-IP mapping is foundational to routing MCA failures | Supports reliable product-aware ownership mapping for labeled cases |
| Normalized ownership accuracy | **76%** (`19/25` actionable owner predictions) | Measures abstraction-aware owner agreement across the actionable subset | Demonstrates useful triage routing even when naming granularity differs |
| Actionable ownership predictions | **25/48** qualified Golden Cases | Distinguishes cases where the evidence produced a named owner from evidence-limited cases | Makes workload and evidence gaps visible instead of hiding them in one score |
| Qualified Golden Cases | **48** | Provides a validated corpus for repeatable regression measurement | Enables controlled comparison of future decoder and workflow changes |

These metrics describe triage and evidence quality. They do not mean that NEXUS independently proves every root cause or replaces hardware validation.

## Engineering Productivity Impact

The following are **qualitative estimates**, not measured time-savings claims:

| Impact area | Expected effect | Basis in current capability |
|---|---|---|
| Faster triage | Less time spent assembling an initial evidence view | Automated ticket, comment, attachment, log, and decoder orchestration |
| Faster ownership isolation | Earlier routing to the likely owning IP or explicit evidence gap | Product-aware bank mapping and ownership evidence ladder |
| Reduced manual log review | Fewer repetitive scans of MCA, boot, BMC, and PythonSV text | Deterministic decoders and timeline extraction |
| Improved repeatability | Same inputs produce the same structured result and collection plan | Offline deterministic report path and regression suite |
| Better RCA consistency | Standardized contradiction, falsification, and missing-evidence language | Evidence reviewer, falsification registry, and provenance reporting |
| Reduced investigation churn | Less repeated collection of artifacts already tried or still missing | Comment timeline, failure requirements, and evidence-blocked Batch mode |

No quantified cycle-time reduction is claimed here because a controlled time-and-motion study has not yet been completed.

## Real Case Studies

### HSD 16031734105: PUNIT versus CCF reporting interpretation

**What NEXUS found**

- The CWF Bank 6 mapping is `PCU/PUnit`, not CCF.
- The original CCF Golden Case expectation was corrected after authoritative bank-table review.
- The case contains PUNIT/FIVR evidence, including MCACOD `0x0402`, MSCOD `0x4A00`, and Bank 6.
- NEXUS treats reporting-bank ownership and originating-source claims as separate evidence questions and avoids promoting an unresolved conflict automatically.

**What engineers later confirmed**

- Socket/platform swap evidence showed the failure followed the PPIN.
- The validated case root cause remained a PUNIT/FIVR silicon defect.

### HSD 16031736237: injection-aware cross-run RCA

**What NEXUS found**

- GNR Bank 20 resolves to `DDR_MCCHAN7`.
- The injected address and failing addresses were not compared across different runs; correlation is reported as undetermined unless same-run pairing exists.
- A UCNA-style injected error followed by node hang/IERR shutdown is classified as a RAS recovery `DEVIATION`, not `MATCHES_EXPECTED`.
- Cross-run evidence showed the same channel failing at different physical addresses.
- Failure persisted after DIMM reseat intervention.

**What engineers later confirmed**

- The investigation documented repeated MCCHAN7 failures across runs and a physical DIMM reseat attempt.
- The combined evidence supported treating the recovery failure and the recurring memory-channel signal as separate but potentially simultaneous issues requiring hardware validation.

## Slide-Ready Bullets

- NEXUS turns distributed HSD, log, MCA, PythonSV, BMC, workload, and history evidence into a reviewable triage report.
- Deterministic decoders decide machine facts; bounded AI improves readability without changing owner, verdict, confidence, contradiction, or posting-gate decisions.
- Batch and bulk workflows make saved-query triage repeatable and read-only, with owner filtering and explicit evidence-blocked states.
- Evidence Reviewer and Falsification Testing add independent challenge to RCA narratives.
- Injection Awareness and Cross-Run Correlation separate expected test behavior from product-level failure signals.
- Verified baseline: 175 automated tests, 48 qualified Golden Cases, 25 actionable owner predictions, 19/25 normalized ownership matches, and 100% labeled bank accuracy.
- Current quality gaps remain visible: first-error extraction and socket provenance are tracked separately from core ownership triage.
- NEXUS is engineering-ready for controlled team deployment; it is not a substitute for hardware confirmation or validated persisted-log collection.

## Roadmap

### Current

- Engineering-ready deterministic RCA and evidence reporting.
- Controlled team deployment ready for read-only triage and approval-gated HSD drafts.
- Batch and bulk analysis available with owner filtering and evidence-blocked collection plans.

### Remaining

1. Complete metadata propagation and artifact lifecycle reporting across every saved-query Batch path.
2. Repair socket and first-error benchmark extraction and remeasure before promoting either field into the Core tier.
3. Complete decoder provenance coverage currently limiting confidence in some reports.
4. Deploy the service on a shared VM with controlled credentials, logging, and read/write policy separation.
5. Run a controlled productivity study before publishing quantitative cycle-time or labor savings.

## Scope and Evidence Boundaries

- HSDES writes remain disabled unless explicitly enabled and approved through the existing gate.
- Bulk query analysis is structurally read-only.
- The evidence reviewer does not import analyzer scoring logic.
- AI-generated prose is optional, independently gated, and rejected if it changes protected facts or introduces unsupported tools or values.
- Productivity impacts above are estimates; the verified claims are the regression, corpus, ownership, and bank metrics listed in this document.
