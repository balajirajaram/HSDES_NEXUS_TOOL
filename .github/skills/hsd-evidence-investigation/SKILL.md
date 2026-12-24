---
name: hsd-evidence-investigation
description: "Use when investigating Intel HSD bugs, HSD triage, root-cause analysis, earliest-divergence analysis, falsification, confidence reporting, or approval-gated HSD comment drafting and publishing."
argument-hint: "Provide an HSD ID or URL and the investigation goal"
user-invocable: true
disable-model-invocation: false
---

# HSD Evidence Investigation

Investigate an HSD without presenting inference as fact. Work read-only by
default. Preserve exact timestamps, IDs, register values, topology, versions,
and quoted log content.

## Evidence Discipline

- Keep ticket claims, raw logs/registers, specifications, and source code as
  separate evidence classes.
- Establish chronology before causality; the first available log is not always
  the first failure.
- Prefer the component that first computes, signals, or fails over a relay,
  reporter, decoder, or shutdown handler.
- State whether evidence is missing, stale, post-intervention, or from a
  different occurrence.
- Explain conflicting evidence rather than silently selecting a convenient
  source. Prefer first-fault telemetry, raw hardware data, contemporaneous
  logs, controlled repros, specs/source, decoder summaries, then ticket text.

## Procedure

1. Retrieve the target HSD, comments, history when supported, attachment
   metadata, and linked artifacts. Record unavailable endpoints or artifacts.
2. Normalize HTML for reading without changing quoted logs.
3. Build chronology: baseline, trigger, earliest demonstrated divergence,
   measurement, intervention, and recovery.
4. State documented expected behavior and observed actual behavior separately.
5. Trace initiation versus relays, aggregators, decoders, and secondary
   shutdown handling. Inspect relevant local source. Query remote code or specs
   only through authorized and unambiguous targets.
6. Form the smallest working hypothesis, list assumptions and alternatives, and
   define a discriminating check with a falsifying observation for each material
   claim.
7. Report confidence separately for locality, trigger, mechanism, and causal
   linkage. Do not promote decoder or comment inference to confirmed fact.

## HSD Draft And Publication

Use exactly these headings for an HSD-ready draft:

```text
Summary:

Observed behavior:

Expected behavior:

Evidence:

Root cause:

Recommended action:

Validation:

Confidence:

Next Steps/Action:
```

Show the complete draft and state that it has not been published. Publish only
after explicit user approval of that draft, only to the specified HSD ID, and
verify the created comment appears exactly once before reporting success.