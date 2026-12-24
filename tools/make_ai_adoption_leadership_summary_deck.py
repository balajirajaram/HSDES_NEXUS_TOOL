from __future__ import annotations

import re
import sys
from pathlib import Path
from typing import Iterable, List, Tuple

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN
from pptx.util import Inches, Pt


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from tools.release_metrics import metric_text  # noqa: E402
SOURCE = ROOT / "docs" / "AI_ADOPTION_LEADERSHIP_SUMMARY.md"
OUT = ROOT / "presentation" / "NEXUS_AI_Adoption_Leadership_Summary.pptx"

NAVY = RGBColor(0x00, 0x32, 0x5A)
BLUE = RGBColor(0x00, 0x68, 0xB5)
GREEN = RGBColor(0x17, 0x7A, 0x4B)
AMBER = RGBColor(0xA4, 0x65, 0x00)
INK = RGBColor(0x18, 0x2B, 0x3A)
GREY = RGBColor(0x5A, 0x6B, 0x7A)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
PALE_BLUE = RGBColor(0xE9, 0xF4, 0xFB)
PALE_GREEN = RGBColor(0xE8, 0xF6, 0xEE)
PALE_AMBER = RGBColor(0xFF, 0xF4, 0xDE)
PALE_GREY = RGBColor(0xF3, 0xF5, 0xF7)


def _clean(value: str) -> str:
    value = re.sub(r"\*\*(.*?)\*\*", r"\1", value)
    value = value.replace("|", " ").strip()
    return re.sub(r"\s+", " ", value)


def _section(markdown: str, heading: str) -> str:
    pattern = rf"^##\s+{re.escape(heading)}\s*$([\s\S]*?)(?=^##\s+|\Z)"
    match = re.search(pattern, markdown, flags=re.MULTILINE)
    return match.group(1).strip() if match else ""


def _paragraphs(section: str) -> List[str]:
    return [_clean(part) for part in re.split(r"\n\s*\n", section) if _clean(part) and not part.lstrip().startswith(("|", "- ", "1."))]


def _bullets(section: str) -> List[str]:
    items: List[str] = []
    for line in section.splitlines():
        stripped = line.strip()
        if stripped.startswith("- "):
            items.append(_clean(stripped[2:]))
        else:
            match = re.match(r"\d+\.\s+(.+)", stripped)
            if match:
                items.append(_clean(match.group(1)))
    return items


def _tables(section: str) -> List[List[List[str]]]:
    tables: List[List[List[str]]] = []
    current: List[List[str]] = []
    for line in section.splitlines():
        if line.strip().startswith("|"):
            cells = [_clean(cell) for cell in line.strip().strip("|").split("|")]
            if cells and not all(re.fullmatch(r":?-{3,}:?", cell.replace(" ", "")) for cell in cells):
                current.append(cells)
        elif current:
            tables.append(current)
            current = []
    if current:
        tables.append(current)
    return tables


def text(slide, value: str, x: float, y: float, w: float, h: float,
         size: int = 16, color=INK, bold: bool = False, align=None):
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


def header(slide, title: str, subtitle: str, number: int) -> None:
    bar = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, Inches(13.333), Inches(0.9))
    bar.fill.solid()
    bar.fill.fore_color.rgb = NAVY
    bar.line.fill.background()
    text(slide, title, 0.5, 0.11, 12.1, 0.38, 24, WHITE, True)
    text(slide, subtitle, 0.53, 0.57, 12.0, 0.18, 10, RGBColor(0xC9, 0xD6, 0xEA))
    text(slide, f"Intel Confidential | {number}", 0.5, 7.15, 12.0, 0.16, 8, GREY)


def card(slide, x: float, y: float, w: float, h: float, title: str, body: str,
         fill=PALE_BLUE, edge=BLUE, size: int = 13) -> None:
    shape = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    shape.fill.solid()
    shape.fill.fore_color.rgb = fill
    shape.line.color.rgb = edge
    text(slide, title, x + 0.15, y + 0.12, w - 0.3, 0.24, 10, edge, True)
    text(slide, body, x + 0.15, y + 0.42, w - 0.3, h - 0.48, size, INK)


def bullet_box(slide, items: Iterable[str], x: float, y: float, w: float, h: float, size: int = 13) -> None:
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    box.text_frame.word_wrap = True
    for index, item in enumerate(items):
        p = box.text_frame.paragraphs[0] if index == 0 else box.text_frame.add_paragraph()
        p.text = item
        p.font.size = Pt(size)
        p.font.color.rgb = INK
        p.space_after = Pt(7)


def metric(slide, x: float, y: float, w: float, value: str, label: str, detail: str,
           fill=PALE_GREEN, edge=GREEN) -> None:
    card(slide, x, y, w, 1.16, label, detail, fill, edge, 9)
    text(slide, value, x + 0.15, y + 0.38, w - 0.3, 0.32, 21, edge, True)


def simple_table(slide, rows: List[List[str]], x: float, y: float, w: float, h: float,
                 widths: Tuple[float, ...], font_size: int = 8) -> None:
    table = slide.shapes.add_table(len(rows), len(rows[0]), Inches(x), Inches(y), Inches(w), Inches(h)).table
    for index, width in enumerate(widths):
        table.columns[index].width = Inches(width)
    for row_index, row in enumerate(rows):
        for col_index, value in enumerate(row):
            cell = table.cell(row_index, col_index)
            cell.text = value
            fill = NAVY if row_index == 0 else (PALE_GREY if row_index % 2 else WHITE)
            cell.fill.solid()
            cell.fill.fore_color.rgb = fill
            for paragraph in cell.text_frame.paragraphs:
                paragraph.font.size = Pt(font_size)
                paragraph.font.bold = row_index == 0
                paragraph.font.color.rgb = WHITE if row_index == 0 else INK


def build() -> None:
    markdown = SOURCE.read_text(encoding="utf-8")
    executive = _paragraphs(_section(markdown, "Executive Summary"))
    impact_table = _tables(_section(markdown, "AI Tools and Workflow Impact"))[0]
    workflow = _bullets(_section(markdown, "Triage Workflow Impact"))
    metrics_table = _tables(_section(markdown, "Verified Metrics"))[0]
    executive_bullets = _bullets(_section(markdown, "Executive Bullets"))
    business = _paragraphs(_section(markdown, "Business Impact Summary"))
    savings = _bullets(_section(markdown, "Business Impact Summary"))

    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank = prs.slide_layouts[6]

    slide = prs.slides.add_slide(blank)
    header(slide, "NEXUS AI Adoption Summary", "Cluster triage and HSD evidence investigation", 1)
    text(slide, "Audience: Jacqueline Zager", 0.7, 1.16, 4.0, 0.25, 13, NAVY, True)
    card(slide, 0.7, 1.62, 5.9, 2.15, "Executive summary", "\n\n".join(executive[:2]), PALE_BLUE, BLUE, 14)
    card(slide, 6.95, 1.62, 5.65, 2.15, "Adoption boundary", "NEXUS accelerates routing and evidence review, while engineering confirmation and hardware validation remain required before closure.", PALE_GREEN, GREEN, 15)
    metric(slide, 0.7, 4.35, 2.25, metric_text('pytest.passed', 'n/a'), "AUTOMATED TESTS", "Leadership baseline", PALE_GREEN, GREEN)
    metric(slide, 3.12, 4.35, 2.25, "100%", "BANK ACCURACY", "Labeled bank subset", PALE_GREEN, GREEN)
    metric(slide, 5.54, 4.35, 2.25, metric_text('benchmark.normalized_accuracy', 'n/a'), "OWNER ACCURACY", "Normalized owner", PALE_BLUE, BLUE)
    metric(slide, 7.96, 4.35, 2.25, metric_text('benchmark.actionable', 'n/a'), "ACTIONABLE", "Owner predictions", PALE_AMBER, AMBER)
    metric(slide, 10.38, 4.35, 2.25, "48", "GOLDEN CASES", "Qualified corpus", PALE_BLUE, BLUE)
    card(slide, 0.7, 5.95, 11.9, 0.62, "Core message", "Structured evidence, deterministic RCA controls, explicit gaps, and bounded AI readability support for higher-throughput triage.", PALE_AMBER, AMBER, 13)

    slide = prs.slides.add_slide(blank)
    header(slide, "AI Tools and Workflow Impact", "Manual triage steps mapped to NEXUS-assisted capability", 2)
    simple_table(slide, impact_table, 0.45, 1.25, 12.45, 5.45, (2.15, 3.4, 3.35, 3.2), 8)

    slide = prs.slides.add_slide(blank)
    header(slide, "Triage Workflow Impact", "From ticket ingestion to approval-gated RCA action", 3)
    fills = [PALE_BLUE, PALE_GREEN, PALE_AMBER, PALE_BLUE, PALE_GREEN]
    edges = [BLUE, GREEN, AMBER, BLUE, GREEN]
    for index, item in enumerate(workflow[:5]):
        title, _, body = item.partition(":")
        x = 0.55 + index * 2.55
        card(slide, x, 1.45, 2.3, 2.2, title, body.strip(), fills[index], edges[index], 12)
        if index < 4:
            text(slide, ">", x + 2.32, 2.36, 0.2, 0.25, 18, BLUE, True, PP_ALIGN.CENTER)
    card(slide, 0.8, 4.55, 5.55, 1.35, "What changes for the team", "Evidence gaps, contradictions, owner routing, and next collection action become explicit review artifacts instead of repeated manual reconstruction.", PALE_BLUE, BLUE, 14)
    card(slide, 6.9, 4.55, 5.55, 1.35, "What stays controlled", "Posting remains approval-gated. AI does not decide scoring, confidence, verdict, ownership, or benchmark expectations.", PALE_GREEN, GREEN, 14)

    slide = prs.slides.add_slide(blank)
    header(slide, "Verified Metrics", "Measured baseline from the leadership summary", 4)
    simple_table(slide, metrics_table, 0.8, 1.35, 11.75, 3.35, (3.6, 2.0, 5.9), 10)
    card(slide, 0.9, 5.25, 5.6, 1.0, "Interpretation", "These are triage-quality metrics, not a claim that NEXUS independently proves every root cause.", PALE_AMBER, AMBER, 14)
    card(slide, 6.85, 5.25, 5.6, 1.0, "Leadership takeaway", "The current baseline supports controlled read-only rollout with measured productivity tracking.", PALE_GREEN, GREEN, 14)

    slide = prs.slides.add_slide(blank)
    header(slide, "Executive Bullets", "Capabilities that matter for wider team rollout", 5)
    bullet_box(slide, executive_bullets[:4], 0.75, 1.35, 5.7, 3.1, 14)
    bullet_box(slide, executive_bullets[4:], 6.9, 1.35, 5.7, 3.1, 14)
    card(slide, 0.8, 5.35, 11.7, 0.95, "Baseline", f"Measured baseline resolved from audit_outputs/release_metrics.json — tests: {metric_text('pytest.passed', 'n/a')}, qualified golden cases, actionable predictions, and normalized owner accuracy. Regenerate the metrics artifact for current values.", PALE_BLUE, BLUE, 15)

    slide = prs.slides.add_slide(blank)
    header(slide, "Business Impact and Adoption", "Qualitative savings now; quantified savings after shadow-mode measurement", 6)
    card(slide, 0.75, 1.25, 5.75, 1.72, "Expected impact", business[0] if business else "", PALE_GREEN, GREEN, 14)
    card(slide, 6.85, 1.25, 5.75, 1.72, "Adoption model", business[-1] if business else "", PALE_BLUE, BLUE, 14)
    text(slide, "Shadow-mode measures", 0.8, 3.45, 3.2, 0.25, 15, NAVY, True)
    bullet_box(slide, savings, 0.85, 3.85, 5.55, 1.9, 13)
    card(slide, 6.85, 3.75, 5.75, 1.7, "Leadership decision", "Proceed with controlled team deployment in read-only mode, keep weak/contradictory cases visible, and measure time-to-handoff before claiming quantified company savings.", PALE_AMBER, AMBER, 14)

    OUT.parent.mkdir(parents=True, exist_ok=True)
    prs.save(OUT)
    print(f"PPTX: {OUT}")
    print(f"SOURCE: {SOURCE}")
    print(f"SLIDES: {len(prs.slides)}")


if __name__ == "__main__":
    build()