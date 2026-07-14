"""
Export a PageResult (or list of them) to various formats:
JSON, CSV, Markdown report, Word (.docx), PDF.
"""

import csv
import json
import logging
from typing import List

from .agent import PageResult

logger = logging.getLogger("webscraper")


# --------------------------------------------------------------------------- #
# Raw data exports
# --------------------------------------------------------------------------- #
def save_json(results: List[PageResult], path: str):
    with open(path, "w", encoding="utf-8") as f:
        json.dump([r.to_dict() for r in results], f, indent=2, ensure_ascii=False)
    logger.info(f"Saved JSON -> {path}")


def save_csv(results: List[PageResult], path: str):
    fieldnames = [
        "url",
        "status",
        "status_code",
        "title",
        "meta_description",
        "headings",
        "links",
        "images",
        "paragraphs",
        "error",
    ]
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for r in results:
            row = r.to_dict()
            for key in ("headings", "links", "images", "paragraphs"):
                row[key] = " | ".join(row[key]) if row[key] else ""
            writer.writerow(row)
    logger.info(f"Saved CSV -> {path}")


# --------------------------------------------------------------------------- #
# Readable report exports
# --------------------------------------------------------------------------- #
def generate_report(result: PageResult) -> str:
    """Turn a single PageResult into a clean, readable Markdown report.
    Uses headings and bullet lists only - no tables."""
    lines = []

    title = result.title or result.url
    lines.append(f"# {title}")
    lines.append(f"**Source:** {result.url}")
    lines.append("")

    if result.status != "success":
        lines.append("## Scrape Failed")
        lines.append(f"- Reason: {result.error or 'Unknown error'}")
        return "\n".join(lines)

    if result.meta_description:
        lines.append("## Summary")
        lines.append(result.meta_description)
        lines.append("")

    if result.headings:
        lines.append("## Key Sections")
        for h in result.headings:
            lines.append(f"- {h}")
        lines.append("")

    if result.paragraphs:
        lines.append("## Highlights")
        for p in result.paragraphs:
            lines.append(f"- {p}")
        lines.append("")

    if result.links:
        lines.append("## Notable Links")
        for link in result.links[:15]:
            lines.append(f"- {link}")
        lines.append("")

    if result.images:
        lines.append("## Images Found")
        lines.append(f"- {len(result.images)} image(s) detected on the page")
        lines.append("")

    lines.append("---")
    lines.append(f"*Report generated automatically from {result.url}*")

    return "\n".join(lines)


def save_report(result: PageResult, path: str):
    report = generate_report(result)
    with open(path, "w", encoding="utf-8") as f:
        f.write(report)
    logger.info(f"Saved report -> {path}")


def save_report_docx(result: PageResult, path: str):
    """Save the report as a Word (.docx) document with real headings and
    bullet lists (not plain text) - opens cleanly in Word/Google Docs."""
    try:
        from docx import Document
        from docx.shared import Pt
    except ImportError:
        logger.error("python-docx is not installed. Run: pip install python-docx")
        raise

    doc = Document()
    title = result.title or result.url

    doc.add_heading(title, level=0)
    p = doc.add_paragraph()
    run = p.add_run(f"Source: {result.url}")
    run.italic = True
    run.font.size = Pt(9)

    if result.status != "success":
        doc.add_heading("Scrape Failed", level=1)
        doc.add_paragraph(
            f"Reason: {result.error or 'Unknown error'}", style="List Bullet"
        )
        doc.save(path)
        logger.info(f"Saved Word document -> {path}")
        return

    if result.meta_description:
        doc.add_heading("Summary", level=1)
        doc.add_paragraph(result.meta_description)

    if result.headings:
        doc.add_heading("Key Sections", level=1)
        for h in result.headings:
            doc.add_paragraph(h, style="List Bullet")

    if result.paragraphs:
        doc.add_heading("Highlights", level=1)
        for para in result.paragraphs:
            doc.add_paragraph(para, style="List Bullet")

    if result.links:
        doc.add_heading("Notable Links", level=1)
        for link in result.links[:15]:
            doc.add_paragraph(link, style="List Bullet")

    if result.images:
        doc.add_heading("Images Found", level=1)
        doc.add_paragraph(
            f"{len(result.images)} image(s) detected on the page", style="List Bullet"
        )

    footer = doc.add_paragraph()
    run = footer.add_run(f"Report generated automatically from {result.url}")
    run.italic = True
    run.font.size = Pt(8)

    doc.save(path)
    logger.info(f"Saved Word document -> {path}")


def save_report_pdf(result: PageResult, path: str):
    """Save the report as a PDF with real headings and bullet lists
    (not plain text) using reportlab."""
    try:
        from reportlab.lib.pagesizes import LETTER
        from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
        from reportlab.lib.units import inch
        from reportlab.platypus import (
            SimpleDocTemplate,
            Paragraph,
            Spacer,
            ListFlowable,
            ListItem,
        )
    except ImportError:
        logger.error("reportlab is not installed. Run: pip install reportlab")
        raise

    styles = getSampleStyleSheet()
    body_style = styles["BodyText"]
    italic_small = ParagraphStyle(
        "ItalicSmall", parent=styles["Normal"], fontSize=8, textColor="#555555"
    )

    def escape(text: str) -> str:
        return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

    story = []
    title = result.title or result.url
    story.append(Paragraph(escape(title), styles["Title"]))
    story.append(Paragraph(f"<i>Source: {escape(result.url)}</i>", italic_small))
    story.append(Spacer(1, 0.25 * inch))

    if result.status != "success":
        story.append(Paragraph("Scrape Failed", styles["Heading1"]))
        story.append(
            Paragraph(escape(f"Reason: {result.error or 'Unknown error'}"), body_style)
        )
        SimpleDocTemplate(path, pagesize=LETTER).build(story)
        logger.info(f"Saved PDF -> {path}")
        return

    def bullet_list(items):
        return ListFlowable(
            [ListItem(Paragraph(escape(i), body_style)) for i in items],
            bulletType="bullet",
        )

    if result.meta_description:
        story.append(Paragraph("Summary", styles["Heading1"]))
        story.append(Paragraph(escape(result.meta_description), body_style))
        story.append(Spacer(1, 0.15 * inch))

    if result.headings:
        story.append(Paragraph("Key Sections", styles["Heading1"]))
        story.append(bullet_list(result.headings))
        story.append(Spacer(1, 0.15 * inch))

    if result.paragraphs:
        story.append(Paragraph("Highlights", styles["Heading1"]))
        story.append(bullet_list(result.paragraphs))
        story.append(Spacer(1, 0.15 * inch))

    if result.links:
        story.append(Paragraph("Notable Links", styles["Heading1"]))
        story.append(bullet_list(result.links[:15]))
        story.append(Spacer(1, 0.15 * inch))

    if result.images:
        story.append(Paragraph("Images Found", styles["Heading1"]))
        story.append(
            Paragraph(
                escape(f"{len(result.images)} image(s) detected on the page"),
                body_style,
            )
        )
        story.append(Spacer(1, 0.15 * inch))

    story.append(Spacer(1, 0.3 * inch))
    story.append(
        Paragraph(
            f"<i>Report generated automatically from {escape(result.url)}</i>",
            italic_small,
        )
    )

    SimpleDocTemplate(path, pagesize=LETTER).build(story)
    logger.info(f"Saved PDF -> {path}")


def print_summary(results: List[PageResult]):
    ok = sum(1 for r in results if r.status == "success")
    failed = len(results) - ok
    print("\n" + "=" * 60)
    print(f"SCRAPE SUMMARY: {ok} succeeded, {failed} failed, {len(results)} total")
    print("=" * 60)
    for r in results:
        if r.status == "success":
            print(f"\n[OK] {r.url}")
            print(f"     Title: {r.title}")
            if r.meta_description:
                print(f"     Description: {r.meta_description[:100]}")
            print(f"     Headings found: {len(r.headings)}")
            print(f"     Links found: {len(r.links)}")
            print(f"     Images found: {len(r.images)}")
        else:
            print(f"\n[FAILED] {r.url}")
            print(f"     Reason: {r.error}")
    print()
