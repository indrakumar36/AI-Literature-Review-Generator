"""Report export module for generating downloadable PDF, DOCX, Markdown, and JSON reports."""

from __future__ import annotations

import json
import re
from datetime import datetime
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Inches, Pt, RGBColor
from reportlab.lib import colors
from reportlab.lib.pagesizes import LETTER
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)


def _slugify(text: str) -> str:
    slug = re.sub(r"[^a-zA-Z0-9]+", "_", text).strip("_").lower()
    return slug[:45] or "literature_review"


def _add_page_number(canvas, doc):
    canvas.saveState()
    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(colors.HexColor("#64748b"))
    canvas.drawRightString(LETTER[0] - 0.75 * inch, 0.45 * inch, f"AI Literature Review Generator (AI-PR-010)  |  Page {doc.page}")
    canvas.restoreState()


def export_to_pdf(review_data: dict[str, Any], output_path: Path) -> Path:
    """Export the structured 12-section literature review to a styled PDF."""
    sections = review_data.get("sections", {})
    quality = review_data.get("quality_score", {})

    doc = SimpleDocTemplate(
        str(output_path),
        pagesize=LETTER,
        leftMargin=0.75 * inch,
        rightMargin=0.75 * inch,
        topMargin=0.75 * inch,
        bottomMargin=0.7 * inch,
        title=sections.get("title", "Literature Review"),
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "ReviewTitle",
        parent=styles["Title"],
        fontName="Helvetica-Bold",
        fontSize=19,
        leading=24,
        textColor=colors.HexColor("#0f294a"),
        spaceAfter=10,
    )
    meta_style = ParagraphStyle(
        "ReviewMeta",
        parent=styles["Normal"],
        fontSize=9.5,
        leading=13,
        textColor=colors.HexColor("#475569"),
        spaceAfter=14,
    )
    h1_style = ParagraphStyle(
        "SectionH1",
        parent=styles["Heading1"],
        fontName="Helvetica-Bold",
        fontSize=13,
        leading=17,
        textColor=colors.HexColor("#1e3a8a"),
        spaceBefore=14,
        spaceAfter=6,
    )
    body_style = ParagraphStyle(
        "ReviewBody",
        parent=styles["Normal"],
        fontSize=10,
        leading=14.5,
        textColor=colors.HexColor("#1e293b"),
        spaceAfter=7,
    )
    cell_style = ParagraphStyle(
        "TableCell",
        parent=styles["Normal"],
        fontSize=8,
        leading=10.5,
        textColor=colors.HexColor("#0f172a"),
    )

    story: list[Any] = []
    story.append(Paragraph(escape(sections.get("title", "Literature Review")), title_style))
    story.append(
        Paragraph(
            escape(
                f"Generated: {review_data.get('generated_at', '')[:19].replace('T', ' ')} UTC  |  "
                f"Citation Style: {review_data.get('citation_style', 'APA')}  |  "
                f"Quality Score: {quality.get('overall_score', 'N/A')}/100 ({quality.get('grade', '')})  |  "
                f"Engine: {review_data.get('synthesis_engine', 'Local NLP')}"
            ),
            meta_style,
        )
    )

    ordered_sections = [
        ("1. Abstract", sections.get("abstract", "")),
        ("2. Introduction", sections.get("introduction", "")),
        ("3. Research Background", sections.get("research_background", "")),
        ("4. Summary of Reviewed Papers", sections.get("summary_of_reviewed_papers", "")),
        ("5. Comparative Analysis", sections.get("comparative_analysis", "")),
    ]

    for heading, content in ordered_sections:
        story.append(Paragraph(escape(heading), h1_style))
        for para in str(content).split("\n\n"):
            if para.strip():
                story.append(Paragraph(escape(para.strip()).replace("\n", "<br/>"), body_style))

    # Comparative table
    comp_rows = sections.get("comparative_table", [])
    if comp_rows:
        table_data = [[
            Paragraph("<b>Paper Title</b>", cell_style),
            Paragraph("<b>Authors & Year</b>", cell_style),
            Paragraph("<b>Top Keywords</b>", cell_style),
            Paragraph("<b>Key Finding / Highlight</b>", cell_style),
        ]]
        for row in comp_rows:
            table_data.append([
                Paragraph(escape(str(row.get("title", ""))[:85]), cell_style),
                Paragraph(escape(f"{row.get('authors', '')} ({row.get('year', '')})"), cell_style),
                Paragraph(escape(str(row.get("top_keywords", ""))[:75]), cell_style),
                Paragraph(escape(str(row.get("primary_finding", ""))[:130]), cell_style),
            ])
        tbl = Table(table_data, colWidths=[1.8 * inch, 1.35 * inch, 1.45 * inch, 2.35 * inch], repeatRows=1)
        tbl.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#dbeafe")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.HexColor("#0f294a")),
            ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#cbd5e1")),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
            ("TOPPADDING", (0, 0), (-1, -1), 5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ]))
        story.append(Spacer(1, 6))
        story.append(tbl)
        story.append(Spacer(1, 8))

    remaining_sections = [
        ("6. Key Research Themes", sections.get("key_research_themes", "")),
        ("7. Citation Analysis", sections.get("citation_analysis", "")),
        ("8. Research Gaps", sections.get("research_gaps", "")),
        ("9. Future Research Directions", sections.get("future_research_directions", "")),
        ("10. Conclusion", sections.get("conclusion", "")),
    ]
    for heading, content in remaining_sections:
        story.append(Paragraph(escape(heading), h1_style))
        for para in str(content).split("\n\n"):
            if para.strip():
                story.append(Paragraph(escape(para.strip()).replace("\n", "<br/>"), body_style))

    refs = sections.get("references", [])
    story.append(Paragraph("11. References", h1_style))
    for ref in refs:
        story.append(Paragraph(escape(str(ref)), body_style))

    doc.build(story, onFirstPage=_add_page_number, onLaterPages=_add_page_number)
    return output_path


def export_to_docx(review_data: dict[str, Any], output_path: Path) -> Path:
    """Export the structured 12-section literature review to a formatted Word (.docx) document."""
    sections = review_data.get("sections", {})
    quality = review_data.get("quality_score", {})

    document = Document()
    normal_style = document.styles["Normal"]
    normal_style.font.name = "Calibri"
    normal_style.font.size = Pt(11)

    title_para = document.add_paragraph()
    title_para.alignment = WD_ALIGN_PARAGRAPH.LEFT
    run = title_para.add_run(sections.get("title", "Literature Review"))
    run.bold = True
    run.font.size = Pt(20)
    run.font.color.rgb = RGBColor(15, 41, 74)

    meta_para = document.add_paragraph()
    meta_run = meta_para.add_run(
        f"AI Literature Review Generator (AI-PR-010) | Citation Style: {review_data.get('citation_style', 'APA')} | "
        f"Quality Score: {quality.get('overall_score', 'N/A')}/100 ({quality.get('grade', '')})"
    )
    meta_run.font.size = Pt(9.5)
    meta_run.font.color.rgb = RGBColor(100, 116, 139)

    def add_section(heading_text: str, body_text: str) -> None:
        h = document.add_heading(heading_text, level=1)
        for r in h.runs:
            r.font.color.rgb = RGBColor(30, 58, 138)
        for block in str(body_text).split("\n\n"):
            if block.strip():
                p = document.add_paragraph(block.strip())
                p.paragraph_format.space_after = Pt(6)

    add_section("1. Abstract", sections.get("abstract", ""))
    add_section("2. Introduction", sections.get("introduction", ""))
    add_section("3. Research Background", sections.get("research_background", ""))
    add_section("4. Summary of Reviewed Papers", sections.get("summary_of_reviewed_papers", ""))
    add_section("5. Comparative Analysis", sections.get("comparative_analysis", ""))

    comp_rows = sections.get("comparative_table", [])
    if comp_rows:
        table = document.add_table(rows=1, cols=4)
        table.style = "Light Grid Accent 1"
        hdr = table.rows[0].cells
        hdr[0].text = "Paper Title"
        hdr[1].text = "Authors & Year"
        hdr[2].text = "Top Keywords"
        hdr[3].text = "Key Finding"
        for row in comp_rows:
            cells = table.add_row().cells
            cells[0].text = str(row.get("title", ""))[:90]
            cells[1].text = f"{row.get('authors', '')} ({row.get('year', '')})"
            cells[2].text = str(row.get("top_keywords", ""))[:80]
            cells[3].text = str(row.get("primary_finding", ""))[:150]
        document.add_paragraph("")

    add_section("6. Key Research Themes", sections.get("key_research_themes", ""))
    add_section("7. Citation Analysis", sections.get("citation_analysis", ""))
    add_section("8. Research Gaps", sections.get("research_gaps", ""))
    add_section("9. Future Research Directions", sections.get("future_research_directions", ""))
    add_section("10. Conclusion", sections.get("conclusion", ""))

    h_ref = document.add_heading("11. References", level=1)
    for r in h_ref.runs:
        r.font.color.rgb = RGBColor(30, 58, 138)
    for ref in sections.get("references", []):
        p = document.add_paragraph(str(ref))
        p.paragraph_format.left_indent = Inches(0.25)
        p.paragraph_format.space_after = Pt(4)

    document.save(str(output_path))
    return output_path


def export_to_markdown(review_data: dict[str, Any], output_path: Path) -> Path:
    """Export the generated literature review as clean Markdown."""
    s = review_data.get("sections", {})
    q = review_data.get("quality_score", {})
    lines = [
        f"# {s.get('title', 'Literature Review')}",
        "",
        f"**Quality Score:** {q.get('overall_score', 'N/A')}/100 ({q.get('grade', '')}) | "
        f"**Citation Style:** {review_data.get('citation_style', 'APA')} | "
        f"**Engine:** {review_data.get('synthesis_engine', '')}",
        "",
        "## Abstract",
        s.get("abstract", ""),
        "",
        "## Introduction",
        s.get("introduction", ""),
        "",
        "## Research Background",
        s.get("research_background", ""),
        "",
        "## Summary of Reviewed Papers",
        s.get("summary_of_reviewed_papers", ""),
        "",
        "## Comparative Analysis",
        s.get("comparative_analysis", ""),
        "",
        "## Key Research Themes",
        s.get("key_research_themes", ""),
        "",
        "## Citation Analysis",
        s.get("citation_analysis", ""),
        "",
        "## Research Gaps",
        s.get("research_gaps", ""),
        "",
        "## Future Research Directions",
        s.get("future_research_directions", ""),
        "",
        "## Conclusion",
        s.get("conclusion", ""),
        "",
        "## References",
        *[f"- {r}" for r in s.get("references", [])],
    ]
    output_path.write_text("\n".join(lines), encoding="utf-8")
    return output_path


def generate_export_bundle(review_data: dict[str, Any], output_dir: Path) -> dict[str, Any]:
    """Generate PDF, DOCX, Markdown, and JSON exports for the current review."""
    output_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    base_name = f"{_slugify(review_data.get('sections', {}).get('title', 'review'))}_{stamp}"

    pdf_path = export_to_pdf(review_data, output_dir / f"{base_name}.pdf")
    docx_path = export_to_docx(review_data, output_dir / f"{base_name}.docx")
    md_path = export_to_markdown(review_data, output_dir / f"{base_name}.md")
    json_path = output_dir / f"{base_name}.json"
    json_path.write_text(json.dumps(review_data, indent=2), encoding="utf-8")

    return {
        "bundle_id": base_name,
        "title": review_data.get("sections", {}).get("title", "Literature Review"),
        "created_at": datetime.now().isoformat(timespec="seconds"),
        "quality_score": review_data.get("quality_score", {}).get("overall_score", 0),
        "files": {
            "pdf": {"filename": pdf_path.name, "size_kb": round(pdf_path.stat().st_size / 1024, 1)},
            "docx": {"filename": docx_path.name, "size_kb": round(docx_path.stat().st_size / 1024, 1)},
            "markdown": {"filename": md_path.name, "size_kb": round(md_path.stat().st_size / 1024, 1)},
            "json": {"filename": json_path.name, "size_kb": round(json_path.stat().st_size / 1024, 1)},
        },
    }
