from __future__ import annotations

from pathlib import Path
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN
from pptx.util import Inches, Pt

import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from tools.release_metrics import metric_text  # noqa: E402
OUT = ROOT / "presentation" / "NEXUS_Leadership_AI_Adoption.pptx"
NAVY = RGBColor(0x00, 0x32, 0x5A)
BLUE = RGBColor(0x00, 0x68, 0xB5)
TEAL = RGBColor(0x00, 0x85, 0x7D)
GREEN = RGBColor(0x17, 0x7A, 0x4B)
AMBER = RGBColor(0xA4, 0x65, 0x00)
INK = RGBColor(0x18, 0x2B, 0x3A)
GREY = RGBColor(0x5A, 0x6B, 0x7A)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
PALE_BLUE = RGBColor(0xE9, 0xF4, 0xFB)
PALE_GREEN = RGBColor(0xE8, 0xF6, 0xEE)
PALE_AMBER = RGBColor(0xFF, 0xF4, 0xDE)
PALE_GREY = RGBColor(0xF3, 0xF5, 0xF7)


def text(slide, value, x, y, w, h, size=16, color=INK, bold=False, align=None):
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    box.text_frame.word_wrap = True
    p = box.text_frame.paragraphs[0]
    p.text = str(value)
    p.font.size = Pt(size)
    p.font.color.rgb = color
    p.font.bold = bold
    if align is not None:
        p.alignment = align
    return box


def header(slide, title, subtitle, number):
    bar = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, Inches(13.333), Inches(0.9))
    bar.fill.solid(); bar.fill.fore_color.rgb = NAVY; bar.line.fill.background()
    text(slide, title, 0.5, 0.11, 12, 0.36, 24, WHITE, True)
    text(slide, subtitle, 0.53, 0.56, 12, 0.18, 10, RGBColor(0xC9, 0xD6, 0xEA))
    text(slide, f"Intel Confidential | {number}", 0.5, 7.15, 12, 0.16, 8, GREY)


def card(slide, x, y, w, h, title, body, fill=PALE_BLUE, edge=BLUE, size=13):
    shape = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    shape.fill.solid(); shape.fill.fore_color.rgb = fill; shape.line.color.rgb = edge
    text(slide, title, x + 0.15, y + 0.12, w - 0.3, 0.24, 10, edge, True)
    text(slide, body, x + 0.15, y + 0.43, w - 0.3, h - 0.52, size, INK)


def metric(slide, x, y, w, value, label, detail, fill, edge):
    card(slide, x, y, w, 1.15, label, detail, fill, edge, 9)
    text(slide, value, x + 0.15, y + 0.38, w - 0.3, 0.32, 21, edge, True)


def bullets(slide, items, x, y, w, h, size=14):
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    box.text_frame.word_wrap = True
    for index, item in enumerate(items):
        p = box.text_frame.paragraphs[0] if index == 0 else box.text_frame.add_paragraph()
        p.text = item
        p.font.size = Pt(size)
        p.font.color.rgb = INK
        p.space_after = Pt(9)


def build():
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank = prs.slide_layouts[6]

    # Slide 1: problem and value proposition.
    slide = prs.slides.add_slide(blank)
    header(slide, "Why NEXUS for Cluster Triage", "Leadership review | from distributed evidence to a repeatable engineering action", 1)
    text(slide, "Problem", 0.65, 1.15, 1.4, 0.25, 15, NAVY, True)
    bullets(slide, [
        "High HSD volume and multi-source debug data slow first ownership assignment.",
        "Engineers repeatedly reconstruct chronology, MCA ownership, missing evidence, and next collection steps.",
        "Manual triage quality varies with individual experience and available time.",
    ], 0.72, 1.5, 5.8, 1.5, 14)
    text(slide, "What NEXUS addresses", 6.75, 1.15, 2.7, 0.25, 15, NAVY, True)
    bullets(slide, [
        "Structured, evidence-grounded triage before an engineer invests in a full RCA.",
        "Clear separation of facts, human claims, hypotheses, contradictions, and missing artifacts.",
        "Repeatable routing across GNR, SRF, CWF, DMR, ICX, and SPR evidence patterns.",
    ], 6.82, 1.5, 5.8, 1.5, 14)
    metric(slide, 0.7, 3.45, 2.25, metric_text('pytest.passed', 'n/a'), "AUTOMATED TESTS", "Current regression suite", PALE_GREEN, GREEN)
    metric(slide, 3.12, 3.45, 2.25, "48", "QUALIFIED CASES", "Golden Corpus scope", PALE_BLUE, BLUE)
    metric(slide, 5.54, 3.45, 2.25, metric_text('benchmark.actionable', 'n/a'), "ACTIONABLE", "Named owner predictions", PALE_AMBER, AMBER)
    metric(slide, 7.96, 3.45, 2.25, metric_text('benchmark.normalized_accuracy', 'n/a'), "NORMALIZED OWNER", f"{metric_text('benchmark.actionable', 'n/a')} actionable matches", PALE_GREEN, GREEN)
    metric(slide, 10.38, 3.45, 2.25, "100%", "BANK ACCURACY", "Labeled bank subset", PALE_GREEN, GREEN)
    card(slide, 0.7, 5.12, 5.75, 1.35, "Value proposition", "NEXUS shortens the path to a defensible first triage decision: who owns the signal, what is missing, and what should be collected next.", PALE_BLUE, BLUE, 14)
    card(slide, 6.82, 5.12, 5.75, 1.35, "Control boundary", "Deterministic logic decides facts, ownership, confidence, verdict, contradictions, and posting gates. AI is limited to bounded readability assistance.", PALE_GREEN, GREEN, 14)

    # Slide 2: how it fixes the workflow.
    slide = prs.slides.add_slide(blank)
    header(slide, "How NEXUS Changes the Triage Workflow", "The operating model moves repeated evidence assembly into a reusable pipeline", 2)
    steps = [
        ("1. Ingest", "HSD, comments, attachments, saved queries, real HSDES CSV exports"),
        ("2. Decode", "MCA, BIOS, POST, boot flow, bank ownership, provenance"),
        ("3. Reason", "Chronology, source versus victim, injection and cross-run correlation"),
        ("4. Challenge", "Contradictions, falsification tests, independent evidence review"),
        ("5. Act", "RCA, evidence gap, collection plan, guarded HSD draft"),
    ]
    for index, (title, body) in enumerate(steps):
        x = 0.62 + index * 2.53
        card(slide, x, 1.65, 2.25, 2.05, title, body, [PALE_BLUE, PALE_GREEN, PALE_AMBER, PALE_BLUE, PALE_GREEN][index], [BLUE, GREEN, AMBER, BLUE, GREEN][index], 12)
        if index < len(steps) - 1:
            text(slide, ">", x + 2.27, 2.42, 0.22, 0.3, 18, BLUE, True, PP_ALIGN.CENTER)
    text(slide, "Core feature coverage", 0.65, 4.15, 2.2, 0.25, 15, NAVY, True)
    bullets(slide, [
        "NEXUS RCA engine: structured root-cause and ownership analysis.",
        "Batch/Bulk triage: query URLs, HSDES CSV, owner filtering, streamed review queues.",
        "Evidence Reviewer and Falsification: independent challenge and explicit disproof criteria.",
        "Injection Awareness and Cross-Run Correlation: separate test artifacts from recurring hardware signals.",
        "AutoHSD: controlled targeted collection and before/after evidence comparison.",
    ], 0.72, 4.5, 6.2, 1.95, 13)
    card(slide, 7.25, 4.35, 5.35, 1.8, "Operational outcome", "The result is not just a probable owner. It is a reviewable decision package: evidence on hand, contradictions, missing artifacts, falsification criteria, and next collection action.", PALE_GREEN, GREEN, 15)

    # Slide 3: comparison with BugScout.
    slide = prs.slides.add_slide(blank)
    header(slide, "NEXUS Compared with the Earlier BugScout Workflow", "NEXUS extends the existing debug utilities into an evidence-graded triage loop", 3)
    headers = [(0.65, "Dimension"), (3.0, "Earlier BugScout workflow"), (7.25, "NEXUS workflow")]
    for x, value in headers:
        text(slide, value, x, 1.25, 3.8 if x else 2, 0.28, 12, WHITE, True)
    band = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0.5), Inches(1.17), Inches(12.3), Inches(0.48))
    band.fill.solid(); band.fill.fore_color.rgb = NAVY; band.line.fill.background()
    for x, value in headers:
        text(slide, value, x, 1.28, 3.8 if x else 2, 0.2, 12, WHITE, True)
    rows = [
        ("Primary focus", "Collection, parsing, and report generation workflows", "Evidence-grounded RCA, ownership, confidence, gaps, and next action"),
        ("Input model", "Often run-oriented or workflow-specific", "HSD, comments, attachments, saved queries, CSV, and cross-run evidence"),
        ("Reasoning", "Tool output and workflow report", "Facts versus claims, source/victim analysis, contradiction and falsification"),
        ("Scale", "Prepare/finalize/report and live-debug utilities", "Single HSD, owner-filtered Batch, read-only Bulk Query analysis"),
        ("Safety", "Workflow controls and explicit utilities", "Evidence tiers, independent reviewer, bounded AI, guarded HSD posting"),
        ("Outcome", "Debug artifacts and report generation", "Actionable owner, evidence block reason, collection plan, or validated draft"),
    ]
    y = 1.85
    for i, (a, b, c) in enumerate(rows):
        fill = PALE_GREY if i % 2 else WHITE
        shape = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0.5), Inches(y - 0.08), Inches(12.3), Inches(0.78))
        shape.fill.solid(); shape.fill.fore_color.rgb = fill; shape.line.color.rgb = RGBColor(0xD9, 0xE0, 0xE6)
        text(slide, a, 0.7, y, 2.0, 0.52, 11, NAVY, True)
        text(slide, b, 3.0, y, 3.85, 0.55, 11, INK)
        text(slide, c, 7.25, y, 5.15, 0.55, 11, INK)
        y += 0.85
    text(slide, "NEXUS is a complementary evolution: it reuses existing BugScout utilities while adding evidence discipline and repeatable RCA decision support.", 0.75, 7.0, 11.7, 0.2, 10, GREY)

    # Slide 4: savings and value.
    slide = prs.slides.add_slide(blank)
    header(slide, "Savings to the Company and Team", "Measured coverage today; productivity savings are estimates until shadow-mode timing is completed", 4)
    metric(slide, 0.7, 1.35, 2.75, "Faster", "Initial triage", "Less manual evidence assembly", PALE_GREEN, GREEN)
    metric(slide, 3.65, 1.35, 2.75, "Earlier", "Ownership routing", "Bank/IP and provenance structure", PALE_BLUE, BLUE)
    metric(slide, 6.6, 1.35, 2.75, "Lower", "Review churn", "Missing evidence is explicit", PALE_AMBER, AMBER)
    metric(slide, 9.55, 1.35, 2.75, "Higher", "Repeatability", "Common workflow and review language", PALE_GREEN, GREEN)
    text(slide, "Estimated engineering impact", 0.7, 3.15, 2.8, 0.25, 15, NAVY, True)
    bullets(slide, [
        "Fewer hours spent searching, normalizing, and cross-referencing logs before first triage.",
        "More engineers can use the same evidence and collection vocabulary across Cluster activities.",
        "Less repeated investigation of already-tried paths and known evidence gaps.",
        "Reusable validated patterns reduce the cost of rediscovering similar failures.",
    ], 0.78, 3.5, 6.0, 2.05, 14)
    card(slide, 7.25, 3.4, 5.3, 2.25, "What is measured", f"{metric_text('pytest.passed', 'n/a')} automated tests\n48 qualified Golden Cases\n{metric_text('benchmark.actionable', 'n/a')} actionable owner predictions\n{metric_text('benchmark.normalized_accuracy', 'n/a')} normalized ownership accuracy\n100% labeled bank accuracy\n(source: audit_outputs/release_metrics.json)", PALE_BLUE, BLUE, 15)
    card(slide, 0.7, 6.0, 11.85, 0.6, "Savings measurement next", "Run a shadow-mode study: baseline versus NEXUS time to assign owner, identify missing artifacts, and define next collection.", PALE_AMBER, AMBER, 13)

    # Slide 5: leadership ask and roadmap.
    slide = prs.slides.add_slide(blank)
    header(slide, "Leadership Ask", "Approve controlled adoption with measured outcomes and visible quality gaps", 5)
    card(slide, 0.7, 1.35, 3.75, 2.1, "Now", "Use NEXUS in read-only shadow mode for representative Cluster triage queues. Keep HSD posting explicit and approval-gated.", PALE_GREEN, GREEN, 16)
    card(slide, 4.8, 1.35, 3.75, 2.1, "Measure", "Track triage time, first ownership assignment, missing-evidence identification, and rework/churn against the current process.", PALE_BLUE, BLUE, 16)
    card(slide, 8.9, 1.35, 3.75, 2.1, "Scale", "Deploy on a shared VM after connector, provenance, socket/first-error, and artifact-lifecycle gaps are closed or explicitly accepted.", PALE_AMBER, AMBER, 16)
    text(slide, "Remaining engineering work", 0.7, 4.0, 3.0, 0.25, 15, NAVY, True)
    bullets(slide, [
        "Complete persisted-evidence connectors and artifact lifecycle states.",
        "Repair socket and first-error benchmark extraction before promoting them into core quality.",
        "Complete decoder provenance coverage and shared-VM deployment controls.",
    ], 0.78, 4.35, 6.2, 1.6, 14)
    card(slide, 7.45, 4.18, 5.0, 1.95, "Decision", "NEXUS is engineering-ready for controlled team deployment. Quantified company savings should be claimed only after the shadow-mode measurement.", PALE_GREEN, GREEN, 16)
    text(slide, "Evidence basis: current NEXUS regression suite, Golden Corpus, validated HSD investigations, and live Batch validation.", 0.7, 6.72, 11.7, 0.2, 9, GREY)

    OUT.parent.mkdir(parents=True, exist_ok=True)
    prs.save(OUT)
    print(f"PPTX: {OUT}")
    print("SLIDES: 5")
    print(f"METRICS: tests={metric_text('pytest.passed','n/a')} normalized_owner={metric_text('benchmark.normalized_accuracy','n/a')} actionable={metric_text('benchmark.actionable','n/a')} (source: audit_outputs/release_metrics.json)")


if __name__ == "__main__":
    build()
