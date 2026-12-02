"""Professional server-side PDF report generator using ReportLab."""

import io
from xml.sax.saxutils import escape as xml_escape
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.schemas.assessment import ExamResultResponse
from app.schemas.personality import PersonalityProfileResponse


def generate_exam_result_pdf(result: ExamResultResponse, user_name: str) -> bytes:
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=letter, rightMargin=42, leftMargin=42, topMargin=42, bottomMargin=42)
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle("TitleCustom", parent=styles["Heading1"], textColor=colors.HexColor("#0F172A"), fontSize=18)
    h2_style = ParagraphStyle("H2Custom", parent=styles["Heading2"], textColor=colors.HexColor("#1D4ED8"), fontSize=13, spaceBefore=12)

    elements = [
        Paragraph("QUIZVERSE Assessment Scorecard", title_style),
        Paragraph(f"Candidate: {xml_escape(user_name)} | Assessment: {xml_escape(result.assessment_title)}", styles["Normal"]),
        Paragraph(f"Session ID: {xml_escape(result.session_id)} | Mode: {xml_escape(result.exam_mode.title())} | Submitted: {result.submitted_at.strftime('%Y-%m-%d %H:%M UTC')}", styles["Normal"]),
        Spacer(1, 14),
    ]

    summary_data = [
        ["Metric", "Value", "Metric", "Value"],
        ["Accuracy", f"{result.accuracy_pct}%", "Weighted Score", f"{result.weighted_score_pct}%"],
        ["Correct / Total", f"{result.correct_count} / {result.total_questions}", "Time Taken", f"{result.time_taken_sec} sec"],
        ["Avg Time / Question", f"{result.avg_time_per_question_sec} sec", "Integrity Status", f"{result.review_status.title()} (Risk: {result.proctoring_risk_score})"],
    ]
    tbl = Table(summary_data, colWidths=[125, 130, 125, 130])
    tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1E293B")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("PADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    elements.append(tbl)

    if result.category_breakdown:
        elements.append(Paragraph("Subcategory Breakdown", h2_style))
        cat_rows = [["Topic", "Correct", "Total", "Accuracy"]] + [
            [c.name, str(c.correct), str(c.total), f"{c.accuracy_pct}%"] for c in result.category_breakdown
        ]
        ctbl = Table(cat_rows, colWidths=[240, 80, 80, 110])
        ctbl.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#EFF6FF")),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("PADDING", (0, 0), (-1, -1), 6),
                ]
            )
        )
        elements.append(ctbl)

    elements.append(Paragraph("Actionable Recommendations", h2_style))
    for s in result.improvement_suggestions:
        elements.append(Paragraph(f"• {xml_escape(s)}", styles["Normal"]))

    doc.build(elements)
    return buf.getvalue()


def generate_personality_pdf(profile: PersonalityProfileResponse, user_name: str) -> bytes:
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=letter, rightMargin=42, leftMargin=42, topMargin=42, bottomMargin=42)
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle("TitlePers", parent=styles["Heading1"], textColor=colors.HexColor("#0F172A"), fontSize=18)
    h2_style = ParagraphStyle("H2Pers", parent=styles["Heading2"], textColor=colors.HexColor("#1D4ED8"), fontSize=13, spaceBefore=12)

    elements = [
        Paragraph("QUIZVERSE Personality Reflection Report", title_style),
        Paragraph(f"Participant: {xml_escape(user_name)} | Assessment: {xml_escape(profile.title)}", styles["Normal"]),
        Paragraph(f"Generated: {profile.created_at.strftime('%Y-%m-%d %H:%M UTC')}", styles["Normal"]),
        Spacer(1, 10),
        Paragraph(xml_escape(profile.overall_summary), styles["Normal"]),
        Spacer(1, 10),
        Paragraph("Normalized Dimension Scores (0–100 Self-Report Scale)", h2_style),
    ]

    rows = [["Dimension", "Score", "Band", "Interpretation"]] + [
        [t.trait, f"{t.score}", t.band, Paragraph(xml_escape(t.interpretation), styles["Normal"])] for t in profile.trait_scores
    ]
    tbl = Table(rows, colWidths=[115, 55, 70, 270])
    tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1E293B")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("PADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    elements.append(tbl)

    elements.append(Paragraph("Strength Indicators", h2_style))
    for s in profile.strength_indicators:
        elements.append(Paragraph(f"• {xml_escape(s)}", styles["Normal"]))

    elements.append(Paragraph("Work Environment Preferences", h2_style))
    for w in profile.work_environment_preferences:
        elements.append(Paragraph(f"• {xml_escape(w)}", styles["Normal"]))

    elements.append(Paragraph("Development Areas", h2_style))
    for d in profile.development_areas:
        elements.append(Paragraph(f"• {xml_escape(d)}", styles["Normal"]))

    elements.append(Spacer(1, 14))
    elements.append(Paragraph(f"<i>{xml_escape(profile.disclaimer)}</i>", styles["Normal"]))

    doc.build(elements)
    return buf.getvalue()
