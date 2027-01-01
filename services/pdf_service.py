"""Server-side PDF report generator for CareerAI using ReportLab."""

from __future__ import annotations

from datetime import datetime
from io import BytesIO
from typing import Any
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    HRFlowable,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

import config
from data.careers import TRAITS

# Design palette matching the web UI
NAVY = colors.HexColor("#14243E")
TEAL = colors.HexColor("#0F766E")
CORAL = colors.HexColor("#E86A53")
OFF_WHITE = colors.HexColor("#F8F7F4")
SOFT_TEAL = colors.HexColor("#E6F4F2")
SOFT_CORAL = colors.HexColor("#FDEEEB")
MUTED = colors.HexColor("#526075")
BORDER = colors.HexColor("#DCE2EA")


def _safe(text: Any) -> str:
    return escape(str(text or ""))


def build_report_pdf(
    profile: dict[str, Any],
    matches: list[dict[str, Any]],
    explanations: dict[str, str] | None = None,
    ai_overview: str = "",
) -> BytesIO:
    """Build a clean, readable A4 PDF career guidance report and return its buffer."""
    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=18 * mm,
        bottomMargin=18 * mm,
        title="CareerAI Personal Career Guidance Report",
        author="CareerAI",
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "ReportTitle",
        parent=styles["Heading1"],
        fontName="Helvetica-Bold",
        fontSize=24,
        textColor=NAVY,
        leading=28,
        spaceAfter=4,
    )
    subtitle_style = ParagraphStyle(
        "ReportSubtitle",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=10,
        textColor=MUTED,
        spaceAfter=10,
    )
    section_style = ParagraphStyle(
        "SectionHeading",
        parent=styles["Heading2"],
        fontName="Helvetica-Bold",
        fontSize=13,
        textColor=NAVY,
        spaceBefore=12,
        spaceAfter=6,
    )
    career_title_style = ParagraphStyle(
        "CareerTitle",
        parent=styles["Heading3"],
        fontName="Helvetica-Bold",
        fontSize=14,
        textColor=NAVY,
        leading=17,
    )
    body_style = ParagraphStyle(
        "BodyTextCustom",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=9.5,
        textColor=NAVY,
        leading=14,
        spaceAfter=4,
    )
    muted_style = ParagraphStyle(
        "MutedBody",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=8.5,
        textColor=MUTED,
        leading=12,
    )
    small_label_style = ParagraphStyle(
        "SmallLabel",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=8,
        textColor=TEAL,
        spaceBefore=4,
        spaceAfter=2,
    )

    story: list[Any] = []
    generated_on = datetime.now().strftime("%B %d, %Y")

    # Header banner
    header_table = Table(
        [[
            Paragraph("Career<font color='#0F766E'>AI</font>", title_style),
            Paragraph(f"<b>Guidance Report</b><br/>{_safe(generated_on)}", ParagraphStyle(
                "HeaderRight", parent=subtitle_style, alignment=2, spaceAfter=0
            )),
        ]],
        colWidths=[110 * mm, 64 * mm],
    )
    header_table.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 0),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    story.append(header_table)
    story.append(HRFlowable(width="100%", thickness=1.5, color=TEAL, spaceAfter=10))

    # Guidance disclaimer box
    disclaimer_tbl = Table(
        [[Paragraph(
            f"<b>Important Note:</b> {_safe(config.DISCLAIMER_TEXT)} "
            "No salary figures or unverified statistics are included.",
            ParagraphStyle("Disc", parent=muted_style, textColor=NAVY),
        )]],
        colWidths=[174 * mm],
    )
    disclaimer_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), SOFT_CORAL),
        ("LEFTPADDING", (0, 0), (-1, -1), 10),
        ("RIGHTPADDING", (0, 0), (-1, -1), 10),
        ("TOPPADDING", (0, 0), (-1, -1), 7),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
    ]))
    story.append(disclaimer_tbl)
    story.append(Spacer(1, 8))

    # Student profile summary
    story.append(Paragraph("Your Profile Snapshot", section_style))
    profile_rows = [
        [Paragraph("<b>Education Level</b>", body_style), Paragraph(_safe(profile.get("education_label", "")), body_style)],
        [Paragraph("<b>Favourite Subjects</b>", body_style), Paragraph(_safe(", ".join(profile.get("subjects", []))), body_style)],
    ]
    profile_tbl = Table(profile_rows, colWidths=[44 * mm, 130 * mm])
    profile_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), OFF_WHITE),
        ("BOX", (0, 0), (-1, -1), 0.5, BORDER),
        ("INNERGRID", (0, 0), (-1, -1), 0.5, BORDER),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ("RIGHTPADDING", (0, 0), (-1, -1), 8),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ]))
    story.append(profile_tbl)
    story.append(Spacer(1, 6))

    # Strength ratings table (2 columns of 5 traits)
    ratings = profile.get("ratings", {})
    trait_pairs = []
    half = 5
    for idx in range(half):
        left = TRAITS[idx]
        right = TRAITS[idx + half]
        trait_pairs.append([
            Paragraph(_safe(left["label"]), muted_style),
            Paragraph(f"<b>{ratings.get(left['key'], 0)} / 5</b>", muted_style),
            Paragraph(_safe(right["label"]), muted_style),
            Paragraph(f"<b>{ratings.get(right['key'], 0)} / 5</b>", muted_style),
        ])
    ratings_tbl = Table(trait_pairs, colWidths=[58 * mm, 29 * mm, 58 * mm, 29 * mm])
    ratings_tbl.setStyle(TableStyle([
        ("GRID", (0, 0), (-1, -1), 0.4, BORDER),
        ("BACKGROUND", (0, 0), (-1, -1), colors.white),
        ("LEFTPADDING", (0, 0), (-1, -1), 7),
        ("RIGHTPADDING", (0, 0), (-1, -1), 7),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    story.append(ratings_tbl)

    if ai_overview:
        story.append(Spacer(1, 8))
        overview_tbl = Table(
            [[Paragraph(f"<b>AI Guide Overview:</b> {_safe(ai_overview)}", body_style)]],
            colWidths=[174 * mm],
        )
        overview_tbl.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), SOFT_TEAL),
            ("LEFTPADDING", (0, 0), (-1, -1), 10),
            ("RIGHTPADDING", (0, 0), (-1, -1), 10),
            ("TOPPADDING", (0, 0), (-1, -1), 7),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
        ]))
        story.append(overview_tbl)

    # Top 3 Matches
    story.append(Paragraph("Your Top 3 Matched Careers", section_style))
    exp_map = explanations or {}

    for rank, match in enumerate(matches, start=1):
        explanation_text = exp_map.get(match["id"]) or match.get("fallback_explanation", "")
        header_row = Table(
            [[
                Paragraph(f"#{rank}  {_safe(match['title'])}", career_title_style),
                Paragraph(
                    f"<font color='#0F766E'><b>{match['match_percent']}% match</b></font>  |  {_safe(match['field'])}",
                    ParagraphStyle("Badge", parent=body_style, alignment=2, spaceAfter=0),
                ),
            ]],
            colWidths=[110 * mm, 64 * mm],
        )
        header_row.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), OFF_WHITE),
            ("BOX", (0, 0), (-1, -1), 0.6, BORDER),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("LEFTPADDING", (0, 0), (-1, -1), 9),
            ("RIGHTPADDING", (0, 0), (-1, -1), 9),
            ("TOPPADDING", (0, 0), (-1, -1), 6),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ]))
        story.append(header_row)
        story.append(Spacer(1, 3))
        story.append(Paragraph(_safe(match["summary"]), body_style))

        source_tag = "Why this fits you (AI explanation)" if match["id"] in exp_map else "Why this fits you (strength summary)"
        story.append(Paragraph(source_tag, small_label_style))
        story.append(Paragraph(_safe(explanation_text), body_style))

        story.append(Paragraph("Key skills to build", small_label_style))
        story.append(Paragraph(_safe("  •  ".join(match.get("skills", []))), body_style))

        story.append(Paragraph("Step-by-step roadmap", small_label_style))
        for step_idx, step in enumerate(match.get("roadmap", []), start=1):
            story.append(Paragraph(f"{step_idx}. {_safe(step)}", body_style))

        story.append(Spacer(1, 9))

    story.append(HRFlowable(width="100%", thickness=0.5, color=BORDER, spaceAfter=6))
    story.append(Paragraph(
        "Generated by CareerAI — match percentages are calculated in Python from your self-reported ratings and favourite subjects. "
        "Continue exploring careers, talking with teachers, and testing your interests through real projects.",
        muted_style,
    ))

    def _footer(canvas, doc_obj):
        canvas.saveState()
        canvas.setFont("Helvetica", 8)
        canvas.setFillColor(MUTED)
        canvas.drawString(18 * mm, 10 * mm, "CareerAI — Exploratory Career Guidance Report")
        canvas.drawRightString(A4[0] - 18 * mm, 10 * mm, f"Page {doc_obj.page}")
        canvas.restoreState()

    doc.build(story, onFirstPage=_footer, onLaterPages=_footer)
    buffer.seek(0)
    return buffer
