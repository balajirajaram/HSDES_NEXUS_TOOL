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
OUT = ROOT / "presentation" / "NEXUS_Leadership_Review_2_Slides.pptx"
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
    bar = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, Inches(13.333), Inches(0.92))
    bar.fill.solid(); bar.fill.fore_color.rgb = NAVY; bar.line.fill.background()
    text(slide, title, 0.52, 0.12, 11.9, 0.38, 25, WHITE, True)
    text(slide, subtitle, 0.55, 0.58, 11.8, 0.18, 10, RGBColor(0xC9, 0xD6, 0xEA))
    text(slide, f"Intel Confidential  |  {number}", 0.52, 7.15, 11.8, 0.16, 8, GREY)


def card(slide, x, y, w, h, title, body, fill=PALE_BLUE, edge=BLUE, size=13):
    shape = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    shape.fill.solid(); shape.fill.fore_color.rgb = fill; shape.line.color.rgb = edge
    text(slide, title, x + 0.16, y + 0.12, w - 0.32, 0.24, 10, edge, True)
    text(slide, body, x + 0.16, y + 0.43, w - 0.32, h - 0.52, size, INK)


def metric(slide, x, y, w, value, label, detail, fill, edge):
    card(slide, x, y, w, 1.12, label, detail, fill, edge, 9)
    text(slide, value, x + 0.16, y + 0.38, w - 0.32, 0.32, 21, edge, True)


def add_bullets(slide, items, x, y, w, h, size=13, color=INK):
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    box.text_frame.word_wrap = True
    for i, item in enumerate(items):
        p = box.text_frame.paragraphs[0] if i == 0 else box.text_frame.add_paragraph()
        p.text = item
        p.font.size = Pt(size)
        p.font.color.rgb = color
        p.space_after = Pt(7)


def build():
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank = prs.slide_layouts[6]

    slide = prs.slides.add_slide(blank)
    header(slide, "NEXUS: Evidence-Grounded AI for Cluster Triage", "Leadership review | measured capability, guarded automation, explicit evidence gaps", 1)
    text(slide, "The problem", 0.65, 1.18, 2.0, 0.28, 14, NAVY, True)
    add_bullets(slide, [
        "High-volume HSD triage combines tickets, comments, PythonSV, MCA, crashdumps, BMC, workload context, and history.",
        "Manual work repeatedly reconstructs chronology, ownership, missing evidence, and next collection steps.",
        "The operational need is faster routing without promoting an inference to a fact.",
    ], 0.72, 1.52, 5.75, 1.55, 13)
    text(slide, "The NEXUS response", 6.72, 1.18, 2.5, 0.28, 14, NAVY, True)
    add_bullets(slide, [
        "Deterministic RCA engine for MCA, BIOS, POST, boot flow, ownership, provenance, and evidence completeness.",
        "Batch/bulk triage with saved-query and real HSDES CSV support, owner filtering, and RCA Blocked evidence plans.",
        "Evidence Reviewer, Falsification Testing, Injection Awareness, and Cross-Run Correlation challenge weak narratives.",
    ], 6.78, 1.52, 5.75, 1.55, 13)
    metric(slide, 0.7, 3.42, 2.25, metric_text('pytest.passed', 'n/a'), "AUTOMATED TESTS", "Current full-suite validation", PALE_GREEN, GREEN)
    metric(slide, 3.12, 3.42, 2.25, "48", "QUALIFIED CASES", "Golden Corpus benchmark scope", PALE_BLUE, BLUE)
    metric(slide, 5.54, 3.42, 2.25, metric_text('benchmark.normalized_accuracy', 'n/a'), "NORMALIZED OWNER", f"{metric_text('benchmark.actionable', 'n/a')} actionable predictions", PALE_GREEN, GREEN)
    metric(slide, 7.96, 3.42, 2.25, "100%", "BANK ACCURACY", "Labeled bank subset", PALE_GREEN, GREEN)
    metric(slide, 10.38, 3.42, 2.25, metric_text('benchmark.actionable', 'n/a'), "ACTIONABLE", "Named owner predictions", PALE_AMBER, AMBER)
    card(slide, 0.7, 5.05, 5.75, 1.42, "Measured business relevance", "Reduces repeated evidence assembly and makes missing artifacts visible before an engineer spends time on an unsupported RCA. Productivity benefit is an estimate; no cycle-time study has been claimed.", PALE_BLUE, BLUE, 13)
    card(slide, 6.82, 5.05, 5.75, 1.42, "Operating boundary", "AI is a readability layer. Deterministic logic owns facts, ownership, confidence, verdict, contradiction, and posting-gate decisions. HSDES writes remain explicit and gated.", PALE_GREEN, GREEN, 13)

    slide = prs.slides.add_slide(blank)
    header(slide, "Adoption Path: Useful Now, Measured Next", "Current evidence shows engineering value; remaining gaps are visible and actionable", 2)
    text(slide, "Real cases", 0.65, 1.15, 2.0, 0.25, 14, NAVY, True)
    card(slide, 0.65, 1.5, 3.9, 2.0, "HSD 16031734105", "NEXUS separated reporting-bank interpretation from origin evidence. CWF Bank 6 is PCU/PUnit, not CCF. PPIN socket/platform swap evidence later confirmed a PUNIT/FIVR silicon defect.", PALE_BLUE, BLUE, 12)
    card(slide, 4.72, 1.5, 3.9, 2.0, "HSD 16031736237", "NEXUS identified GNR Bank 20 as DDR_MCCHAN7, classified the injected UCNA hang as a RAS DEVIATION, and detected same-channel failures at different addresses across runs after reseat.", PALE_GREEN, GREEN, 12)
    card(slide, 8.79, 1.5, 3.9, 2.0, "Controlled deployment", "Read-only batch/bulk triage, evidence review, falsification, and guarded HSD drafts are engineering-ready for controlled team use.", PALE_AMBER, AMBER, 12)
    text(slide, "Current gaps and next actions", 0.65, 3.88, 3.2, 0.25, 14, NAVY, True)
    add_bullets(slide, [
        "Saved-query metadata propagation is implemented and verified in the current code path; continue real-query validation across all Batch entry points.",
        "Socket accuracy: 0/2 and First-error accuracy: 1/38 remain under investigation; these are tracked gaps, not hidden by the adoption story.",
        "Artifact lifecycle states and persisted-source connectors remain incomplete; current Batch mode recommends collection and retrieves only supported configured sources.",
        "Complete decoder provenance, then deploy on a shared VM with controlled credentials and read/write separation.",
    ], 0.72, 4.22, 7.15, 1.95, 12)
    card(slide, 8.35, 4.05, 4.35, 2.12, "Leadership decision", "Support a controlled shadow-mode deployment with measured triage-time tracking. Keep benchmark gaps visible; promote socket/first-error into core quality only after extraction is repaired and remeasured.", PALE_BLUE, BLUE, 14)
    text(slide, "Evidence basis: NEXUS release tests, Golden Corpus, validated HSD investigations, and current Batch validation.", 0.65, 6.68, 11.7, 0.2, 9, GREY)

    OUT.parent.mkdir(parents=True, exist_ok=True)
    prs.save(OUT)
    print(f"PPTX: {OUT}")
    print("SLIDES: 2")
    print(f"METRICS: tests={metric_text('pytest.passed','n/a')} normalized_owner={metric_text('benchmark.normalized_accuracy','n/a')} actionable={metric_text('benchmark.actionable','n/a')} (source: audit_outputs/release_metrics.json)")


if __name__ == "__main__":
    build()
