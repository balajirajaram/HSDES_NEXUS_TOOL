# NEXUS PythonSV Policy (Batch 1)

PythonSV stays a required NEXUS capability. "Unsafe PythonSV execution = OFF" means live execution is gated, not removed.

## Mode 1: OFFLINE_ARTIFACT (qualified for Batch 1 on synthetic fixtures)

- Input is a supplied register dump, log or decoded structure. Nothing runs remotely and nothing is executed.
- `app/pythonsv_policy.py:analyze_offline` decodes `mcN_status` / `ia32_mcN_status` registers into the architectural fields (valid, overflow, uncorrected, enabled, misc/addr valid, PCC, MCACOD, MSCOD) with source file and line provenance.
- Input with no machine-check registers is reported as `partial` with `NO_MC_STATUS_REGISTERS_FOUND_IN_SUPPLIED_ARTIFACT`, never as a clean result.
- Evidence results: `NEXUS_PYTHONSV_OFFLINE_RESULTS.csv` (4 synthetic fixtures). No real operator-supplied dump has been run yet.

## Mode 2: LIVE_READ_ONLY (implemented, OFF, not qualified)

Default OFF. Every gate must pass, in this order, before the injected runner is called:

1. Kill switch not engaged.
2. `NEXUS_PYTHONSV_LIVE_READONLY=true` and `NEXUS_PYTHONSV_RUNTIME_AUTHORIZED=true`.
3. A runtime authorization record exists and has not expired.
4. Host is in `NEXUS_PYTHONSV_APPROVED_HOSTS`; actor is in `NEXUS_PYTHONSV_APPROVED_ACTORS`.
5. The command classifies as `READ_ONLY` against a strict allowlist (`sv.<path>` reads, `.read()`, `.show()`, `.showsearch("...")`, `.get()`, `.info()`, `.getaccess()`).

Execution then uses a hard timeout (capped at 120 s), an isolated environment with every credential-shaped variable removed, a redacted operation log, and the kill switch.

## Refused outright

Register or MSR writes, `.write*()`, `.set*()`, `.clear*()`, assignments, configuration mutation, reset, power control, firmware or IFWI changes, arbitrary Python or shell (`;`, `import`, `exec`, `eval`, `os.`, `subprocess`, dunder names), and any SSH or network library. NEXUS never opens SSH itself; the module contains no connection code.

## Status

The overall PythonSV capability is **not** PRODUCTION_VALIDATED. It needs live read-only qualification in a later batch, with an operator-supplied approved host, actor and authorization.
