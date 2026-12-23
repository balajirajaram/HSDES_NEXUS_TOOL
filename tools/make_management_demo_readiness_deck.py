from __future__ import annotations

from pathlib import Path
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.util import Inches, Pt

import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from tools.release_metrics import metric_text  # noqa: E402
OUT = ROOT / "presentation" / "NEXUS_Management_Demo_Readiness.pptx"
NAVY = RGBColor(0x00, 0x32, 0x5A)
BLUE = RGBColor(0x00, 0x68, 0xB5)
GREEN = RGBColor(0x17, 0x7A, 0x4B)
AMBER = RGBColor(0xA4, 0x65, 0x00)
RED = RGBColor(0xB3, 0x2D, 0x2D)
INK = RGBColor(0x18, 0x2B, 0x3A)
GREY = RGBColor(0x5A, 0x6B, 0x7A)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
PALE_BLUE = RGBColor(0xE9, 0xF4, 0xFB)
PALE_GREEN = RGBColor(0xE8, 0xF6, 0xEE)
PALE_AMBER = RGBColor(0xFF, 0xF4, 0xDE)
PALE_RED = RGBColor(0xFD, 0xE9, 0xE9)
PALE_GREY = RGBColor(0xF3, 0xF5, 0xF7)


def text(slide, value, x, y, w, h, size=16, color=INK, bold=False):
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    box.text_frame.word_wrap = True
    p = box.text_frame.paragraphs[0]
    p.text = str(value)
    p.font.size = Pt(size)
    p.font.color.rgb = color
    p.font.bold = bold
    return box


def bullets(slide, items, x, y, w, h, size=14, color=INK):
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    box.text_frame.word_wrap = True
    for i, item in enumerate(items):
        p = box.text_frame.paragraphs[0] if i == 0 else box.text_frame.add_paragraph()
        p.text = item
        p.font.size = Pt(size)
        p.font.color.rgb = color
        p.space_after = Pt(7)


def header(slide, title, subtitle, number):
    bar = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, Inches(13.333), Inches(0.88))
    bar.fill.solid(); bar.fill.fore_color.rgb = NAVY; bar.line.fill.background()
    text(slide, title, 0.5, 0.1, 12, 0.36, 24, WHITE, True)
    text(slide, subtitle, 0.53, 0.55, 12, 0.18, 10, RGBColor(0xC9, 0xD6, 0xEA))
    text(slide, f"Intel Confidential | {number}", 0.5, 7.15, 12, 0.16, 8, GREY)


def card(slide, x, y, w, h, title, body, fill=PALE_BLUE, edge=BLUE, size=13):
    shape = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    shape.fill.solid(); shape.fill.fore_color.rgb = fill; shape.line.color.rgb = edge
    text(slide, title, x + 0.15, y + 0.12, w - 0.3, 0.25, 11, edge, True)
    text(slide, body, x + 0.15, y + 0.45, w - 0.3, h - 0.55, size, INK)


def status_card(slide, x, y, w, title, body, fill, edge):
    card(slide, x, y, w, 2.0, title, body, fill, edge, 13)


def build():
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank = prs.slide_layouts[6]

    slide = prs.slides.add_slide(blank)
    header(slide, "NEXUS: Evidence-Aware HSD Triage and RCA Acceleration", "One workflow for Cluster and Benchtop HSD investigation", 1)
    text(slide, "NEXUS reduces manual evidence discovery and prepares reproducible, evidence-backed investigations while keeping engineers in control.", 0.8, 1.45, 11.7, 0.75, 25, NAVY, True)
    card(slide, 0.8, 3.0, 3.65, 1.65, "Cluster", "Platform + hostname\nHSD TIME RANGE\nPersisted logs\nEvidence analysis", PALE_BLUE, BLUE, 16)
    card(slide, 4.85, 3.0, 3.65, 1.65, "Benchtop", "Ticket + attachments\nLive Debug / PythonSV\nLab NUC handoff\nValidation plan", PALE_GREEN, GREEN, 16)
    card(slide, 8.9, 3.0, 3.65, 1.65, "Governance", "Evidence gates\nHuman review\nRead-only default\nNo unsupported RCA", PALE_AMBER, AMBER, 16)
    text(slide, "Management outcome: faster first triage without turning a similarity match into a fact.", 0.85, 5.65, 11.5, 0.4, 20, GREEN, True)

    slide = prs.slides.add_slide(blank)
    header(slide, "The Problem", "Current engineering workflow is evidence-heavy and repetitive", 2)
    bullets(slide, ["Open HSD.", "Identify platform and node.", "Locate the relevant timestamp.", "Search for logs.", "Download and normalize evidence.", "Decode the failure.", "Prepare experiments or RCA.", "Communicate findings."], 0.9, 1.25, 4.6, 4.9, 16)
    card(slide, 6.3, 1.65, 5.8, 2.2, "NEXUS value", "NEXUS automates the repeatable parts of triage so engineers can focus on technical diagnosis and validation.", PALE_GREEN, GREEN, 20)
    card(slide, 6.3, 4.45, 5.8, 1.25, "Control boundary", "Facts, evidence state, confidence, verdict, ownership, and posting gates remain explicit.", PALE_BLUE, BLUE, 16)

    slide = prs.slides.add_slide(blank)
    header(slide, "One Product, Two Operating Models", "Cluster retrieval and Benchtop debug use different evidence paths", 3)
    card(slide, 0.7, 1.35, 5.8, 4.6, "Cluster HSD", "1. HSDES\n2. Platform and hostname detection\n3. HSD TIME RANGE\n4. Persisted log retrieval\n5. Evidence analysis\n6. RCA or Investigation Guidance", PALE_BLUE, BLUE, 17)
    card(slide, 6.85, 1.35, 5.8, 4.6, "Benchtop HSD", "1. HSDES\n2. Ticket and attachment analysis\n3. Live Debug / PythonSV through lab NUC\n4. Evidence collection\n5. RCA or Validation Plan\n6. No automated SSH without explicit user action", PALE_GREEN, GREEN, 17)

    slide = prs.slides.add_slide(blank)
    header(slide, "Core Analysis Tabs", "Three user-facing paths for individual and queue-scale triage", 4)
    status_card(slide, 0.7, 1.35, 3.8, "Single HSD Analysis", "Deep analysis of one HSD. Inputs: ID, symptoms, pasted/local logs, HSDES attachments. Output: evidence status, RCA status, investigation guidance, reproduction, reviewable report.", PALE_BLUE, BLUE)
    status_card(slide, 4.75, 1.35, 3.8, "Batch Analysis", "Saved-query URLs, article URLs, CSV, IDs, owner filtering, live progress, row-level report links, and evidence-blocked summaries.", PALE_GREEN, GREEN)
    status_card(slide, 8.8, 1.35, 3.8, "Interactive Analysis", "Follow-up Q&A grounded in the latest report. It helps navigate the result without changing evidence or decisions.", PALE_AMBER, AMBER)
    text(slide, "Management benefit: standardize individual triage and scale the same evidence language across queues.", 0.85, 5.9, 11.6, 0.35, 18, NAVY, True)

    slide = prs.slides.add_slide(blank)
    header(slide, "Operations Tabs", "Controlled knowledge and lab-debug workflows", 5)
    status_card(slide, 0.7, 1.3, 3.8, "KB Batch Learning", "Seed reusable knowledge by product, query, or selected HSDs. Historical knowledge remains guidance-only.", PALE_AMBER, AMBER)
    status_card(slide, 4.75, 1.3, 3.8, "Live Debug", "Initialize and track controlled sessions with manual, local, SSH, and auto modes. Use a validated lab session.", PALE_BLUE, BLUE)
    status_card(slide, 8.8, 1.3, 3.8, "PythonSV", "Out-of-band Benchtop diagnosis through a lab NUC. SSH first, WinRM fallback. Credentials are not saved or logged.", PALE_GREEN, GREEN)
    card(slide, 0.7, 4.25, 11.9, 1.35, "Demo rule", "Explain or use controlled fixtures for lab-dependent operations. Do not enter real credentials or connect to a production SUT during the management demo.", PALE_RED, RED, 16)

    slide = prs.slides.add_slide(blank)
    header(slide, "Toolbox Tabs", "Supporting utilities around the investigation workflow", 6)
    card(slide, 0.7, 1.25, 3.8, 1.35, "BugScout Batch", "Prepare prompts, finalize response datasets, and generate HTML reports.", PALE_BLUE, BLUE, 14)
    card(slide, 4.75, 1.25, 3.8, 1.35, "Crashdump Router", "Route supported crashdump input into structured output.", PALE_GREEN, GREEN, 14)
    card(slide, 8.8, 1.25, 3.8, 1.35, "Indexed Log Search", "Index large logs and search bounded context with section filters.", PALE_AMBER, AMBER, 14)
    card(slide, 0.7, 3.1, 5.8, 1.35, "Handbook RAG", "Retrieve technical reference guidance with source provenance. Handbook text is not current-HSD evidence.", PALE_BLUE, BLUE, 14)
    card(slide, 6.85, 3.1, 5.75, 1.35, "Knowledge Base", "Display learned signatures, hypotheses, resolutions, provenance, updates, and hit counts. Raw production content requires curation.", PALE_RED, RED, 14)
    text(slide, "Demo recommendation: use sanitized fixtures and curated views for toolbox content.", 0.85, 5.55, 11.5, 0.35, 18, NAVY, True)

    slide = prs.slides.add_slide(blank)
    header(slide, "Build Status / Roadmap", "Current posture and product direction", 7)
    metric = [(metric_text('pytest.passed', 'n/a'), "Automated tests", "Current full regression (source: audit_outputs/release_metrics.json)", PALE_GREEN, GREEN), ("48", "Qualified Golden Cases", "Separate validation corpus", PALE_BLUE, BLUE), ("Evidence", "Current focus", "Stronger ownership and provenance coverage", PALE_AMBER, AMBER)]
    for i, (value, label, detail, fill, edge) in enumerate(metric):
        x = 0.75 + i * 4.1
        card(slide, x, 1.35, 3.65, 1.55, label, detail, fill, edge, 13)
        text(slide, value, x + 0.15, 1.72, 3.3, 0.35, 25, edge, True)
    card(slide, 0.75, 3.65, 3.65, 1.45, "Now", "Guarded RCA\nSingle and batch analysis with evidence-aware reporting", PALE_BLUE, BLUE, 14)
    card(slide, 4.85, 3.65, 3.65, 1.45, "Next", "Shared deployment\nMake validated workflows easier to operate across teams", PALE_GREEN, GREEN, 14)
    card(slide, 8.95, 3.65, 3.65, 1.45, "Horizon", "Validation at scale\nBroader platform coverage and reusable engineering knowledge", PALE_AMBER, AMBER, 14)

    slide = prs.slides.add_slide(blank)
    header(slide, "Evidence-Gated Governance", "AI assistance with engineering controls and human review", 8)
    text(slide, "What NEXUS does not do", 0.8, 1.2, 3.2, 0.3, 18, NAVY, True)
    bullets(slide, ["Does not post automatically.", "Does not turn weak evidence into confident RCA.", "Does not use historical similarity as current evidence.", "Does not invent owning IP.", "Does not force Cluster collection onto Benchtop systems.", "Does not automatically SSH without explicit user action."], 0.85, 1.65, 5.6, 3.8, 15)
    card(slide, 7.0, 1.65, 5.3, 2.3, "Management message", "Evidence-aware automation with engineers in control.", PALE_GREEN, GREEN, 23)
    card(slide, 7.0, 4.35, 5.3, 1.4, "Safe default", "Read-only analysis, visible evidence gaps, approval-gated publishing, and explicit review for weak or contradictory cases.", PALE_BLUE, BLUE, 15)

    slide = prs.slides.add_slide(blank)
    header(slide, "Recommended Live Demo Sequence", "Demonstrate the workflows that are truthful, safe, and useful", 9)
    bullets(slide, ["1. Open Build Status / Roadmap.", "2. Open Single HSD Analysis.", "3. Demonstrate one Cluster HSD.", "4. Show platform, host, time range, and evidence lifecycle.", "5. Show evidence-gated report.", "6. Preview a small Batch sample.", "7. Ask one grounded Interactive question.", "8. Explain PythonSV without entering credentials.", "9. Show a sanitized Indexed Log Search example.", "10. Close with the roadmap."], 0.85, 1.25, 6.1, 5.2, 15)
    card(slide, 7.3, 1.7, 5.0, 2.0, "Live", "Single HSD\nBatch preview\nInteractive report Q&A\nBuild Status", PALE_GREEN, GREEN, 18)
    card(slide, 7.3, 4.15, 5.0, 1.8, "Explain / screenshot", "KB Learning\nLive Debug\nPythonSV\nBugScout Batch\nKnowledge Base", PALE_AMBER, AMBER, 17)

    slide = prs.slides.add_slide(blank)
    header(slide, "Business Value", "Productivity, quality, and scale", 10)
    card(slide, 0.75, 1.3, 3.75, 3.8, "Productivity", "Reduces manual evidence hunting.\n\nStandardizes initial triage.\n\nGenerates reproducible validation plans.\n\nSupports individual and batch workflows.", PALE_BLUE, BLUE, 17)
    card(slide, 4.8, 1.3, 3.75, 3.8, "Quality", "Separates retrieved artifacts from relevant evidence.\n\nShows Confidence: N/A when evidence is insufficient.\n\nMaintains provenance and lifecycle.\n\nPrevents unsupported conclusions from being posted.", PALE_GREEN, GREEN, 17)
    card(slide, 8.85, 1.3, 3.75, 3.8, "Scale", "One UI for Cluster and Benchtop workflows.\n\nHSD, batch, log, crashdump, handbook, and controlled debug paths.\n\nReusable evidence language across teams.", PALE_AMBER, AMBER, 17)

    slide = prs.slides.add_slide(blank)
    header(slide, "Current Readiness", "Proven capabilities, conditional dependencies, and honest limits", 11)
    status_card(slide, 0.65, 1.25, 3.9, "Proven", "HSD parsing\nBatch preview and owner filtering\nPlatform/hostname extraction\nCluster Log Extractor integration\nWindows authentication\nIntel CA validation\nZIP extraction\nEvidence-gated reporting", PALE_GREEN, GREEN)
    status_card(slide, 4.72, 1.25, 3.9, "Conditional", "Live endpoint availability\nMeaningful retained log data\nStable laboratory NUC\nDNS and internal network\nSource-specific evidence quality", PALE_AMBER, AMBER)
    status_card(slide, 8.79, 1.25, 3.9, "Do Not Overstate", "Automatic RCA for every HSD\nHistorical matches as proof\nAutomated Benchtop SSH everywhere\nEvery tab as production-ready", PALE_RED, RED)
    text(slide, "Accuracy is more important than demo coverage.", 0.85, 5.9, 11.5, 0.35, 20, NAVY, True)

    slide = prs.slides.add_slide(blank)
    header(slide, "Management Ask", "Approve a controlled pilot with measured outcomes", 12)
    bullets(slide, ["1. Approve a controlled team pilot.", "2. Provide stable Cluster and Benchtop canaries.", "3. Support shared service deployment.", "4. Agree on measurable pilot metrics.", "5. Name engineering reviewers for RCA correctness and usefulness."], 0.9, 1.45, 5.9, 3.5, 17)
    card(slide, 7.0, 1.5, 5.2, 2.6, "Closing statement", "NEXUS turns fragmented triage activities into a controlled, evidence-aware engineering workflow for both Cluster and Benchtop systems.", PALE_GREEN, GREEN, 20)
    card(slide, 7.0, 4.55, 5.2, 1.25, "Decision", "Conditional Go: demonstrate validated workflows live; explain or omit unvalidated dependencies.", PALE_AMBER, AMBER, 16)

    OUT.parent.mkdir(parents=True, exist_ok=True)
    prs.save(OUT)
    print(f"PPTX: {OUT}")
    print(f"SLIDES: {len(prs.slides)}")
    print(f"MARKERS: tabs=Core Analysis|Operations|Toolbox|Visibility tests={metric_text('pytest.passed','n/a')} conditional_go=True (source: audit_outputs/release_metrics.json)")


if __name__ == "__main__":
    build()
