# 80% Confidence Ceiling: Demo Fallback

Run from the repository root (no HSD fetch or attachment decoding):

```powershell
.\.venv\Scripts\python.exe -m tools.demo_confidence_ceiling
```

Verified output on 2026-09-28 (whole-process elapsed: 0.484 seconds):

```text
AUTHOR_ATTESTED raw 75 -> 75 (PASS)
AUTHOR_ATTESTED raw 69 -> 69 (PASS)
AUTHOR_ATTESTED raw 63 -> 63 (PASS)
AUTHOR_ATTESTED raw 85 -> 80 (PASS)
AUTHORITATIVE raw 85 -> 85 (PASS)
AUTHORITATIVE raw 85 + comment cap -> 60 (PASS)
6/6 passed
```

This proves the isolated ceiling composition, not a live real-HSD report.
The saved HSD 16031736237 HTML and markdown open, but were generated on
2026-09-17 and display **raw 81% -> capped 60%** under the *old* ceiling.
They are not an earlier-today 80%-rendered artifact; do not show them as one.
No fresh real 80%-capped report was produced for this demo.

If asked: "The 80% ceiling logic passes the isolated checks live. HSD
16031736237 previously had a raw score of 81%, but its saved report shows the
old 60% cap; we have not freshly verified an 80%-rendered real report before
this demo."