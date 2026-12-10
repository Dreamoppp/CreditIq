import io
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.models.assessment import Assessment
from app.services.prediction_service import EDUCATIONAL_DISCLAIMER
from ml.features.contract import FEATURE_LABELS


def generate_assessment_pdf(assessment: Assessment) -> bytes:
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=letter,
        leftMargin=0.65 * inch,
        rightMargin=0.65 * inch,
        topMargin=0.65 * inch,
        bottomMargin=0.65 * inch,
    )
    styles = getSampleStyleSheet()
    navy = colors.HexColor("#0f2544")
    emerald = colors.HexColor("#059669")
    slate_bg = colors.HexColor("#f1f5f9")

    title_style = ParagraphStyle(
        "CreditIQTitle",
        parent=styles["Heading1"],
        fontSize=18,
        textColor=navy,
        spaceAfter=6,
    )
    section_style = ParagraphStyle(
        "CreditIQSection",
        parent=styles["Heading2"],
        fontSize=12,
        textColor=navy,
        spaceBefore=12,
        spaceAfter=6,
    )
    body_style = ParagraphStyle("CreditIQBody", parent=styles["Normal"], fontSize=9.5, leading=13)
    disclaimer_style = ParagraphStyle(
        "CreditIQDisclaimer",
        parent=styles["Normal"],
        fontSize=8.5,
        leading=12,
        textColor=colors.HexColor("#475569"),
    )

    app = assessment.applicant
    pred = assessment.prediction
    mv = pred.model_version

    elements = [
        Paragraph("CreditIQ — Credit Risk Assessment Report", title_style),
        Paragraph(
            f"<b>Assessment Reference:</b> {assessment.assessment_reference} &nbsp;&nbsp;|&nbsp;&nbsp; "
            f"<b>Assessment Date:</b> {pred.predicted_at.strftime('%Y-%m-%d %H:%M UTC')}",
            body_style,
        ),
        Spacer(1, 10),
        Paragraph("1. Risk Prediction Summary", section_style),
    ]

    summary_data = [
        ["Estimated Default Probability", f"{pred.default_probability * 100:.2f}%"],
        ["Risk Category", f"{pred.risk_category} (Low < {pred.threshold_low:.0%}, High >= {pred.threshold_high:.0%})"],
        ["Human Review Status", assessment.human_review_status.replace("_", " ").title()],
        ["Model Version", f"{mv.model_name} v{mv.version} ({mv.algorithm})"],
        ["Artifact SHA-256", mv.artifact_checksum_sha256[:24] + "..."],
    ]
    summary_table = Table(summary_data, colWidths=[2.3 * inch, 4.7 * inch])
    summary_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), slate_bg),
                ("TEXTCOLOR", (0, 0), (0, -1), navy),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
                ("PADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    elements.append(summary_table)

    elements.append(Paragraph("2. Applicant Financial Profile & Ratios", section_style))
    ratios = pred.computed_ratios_json or {}
    profile_data = [
        ["Annual Income", f"${app.annual_income:,.2f}", "Requested Loan Amount", f"${app.loan_amount:,.2f}"],
        ["Loan Tenure / APR", f"{app.loan_tenure_months} mo @ {app.interest_rate:.2f}%", "Existing Debt", f"${app.existing_debt:,.2f}"],
        ["Debt-to-Income Ratio", f"{app.debt_to_income_ratio:.2%}", "Credit Utilization", f"{app.credit_utilization:.1%}"],
        ["Credit History / Employment", f"{app.credit_history_years:.1f} yrs / {app.employment_duration_years:.1f} yrs", "Missed Payments / Defaults", f"{app.missed_payments_count} / {app.previous_defaults_count}"],
        ["Loan Purpose / Housing", f"{app.loan_purpose} / {app.home_ownership}", "Est. Monthly Installment", f"${ratios.get('monthly_installment_estimate', 0):,.2f}"],
    ]
    profile_table = Table(profile_data, colWidths=[1.65 * inch, 1.85 * inch, 1.75 * inch, 1.75 * inch])
    profile_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), slate_bg),
                ("BACKGROUND", (2, 0), (2, -1), slate_bg),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (2, 0), (2, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
                ("PADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    elements.append(profile_table)

    elements.append(Paragraph("3. Explainable AI — Top SHAP Feature Contributions", section_style))
    scale_note = pred.explanations[0].explanation_scale if pred.explanations else "probability"
    elements.append(Paragraph(f"<i>Explanation Scale: {scale_note}</i>", body_style))
    elements.append(Spacer(1, 4))

    shap_rows = [["Rank", "Feature", "Applicant Value", "SHAP Contribution", "Impact"]]
    for exp in pred.explanations[:8]:
        sign = "+" if exp.shap_value >= 0 else ""
        shap_rows.append(
            [
                str(exp.rank),
                FEATURE_LABELS.get(exp.feature_name, exp.feature_name),
                exp.feature_value,
                f"{sign}{exp.shap_value * 100:.2f} pp",
                "Increases Risk" if exp.contribution_direction == "increases_risk" else "Reduces Risk",
            ]
        )
    shap_table = Table(shap_rows, colWidths=[0.5 * inch, 2.2 * inch, 1.3 * inch, 1.5 * inch, 1.5 * inch])
    shap_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), navy),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
                ("PADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    elements.append(shap_table)

    if assessment.review_notes:
        elements.append(Paragraph("4. Human Review Notes", section_style))
        for note in assessment.review_notes[:5]:
            elements.append(
                Paragraph(
                    f"• <b>{note.decision_recommendation.replace('_', ' ').title()}</b> "
                    f"({note.created_at.strftime('%Y-%m-%d %H:%M UTC')}): {note.note_text}",
                    body_style,
                )
            )

    elements.append(Spacer(1, 14))
    elements.append(Paragraph("Model Limitations & Educational-Use Disclaimer", section_style))
    elements.append(Paragraph(EDUCATIONAL_DISCLAIMER, disclaimer_style))
    elements.append(Spacer(1, 4))
    elements.append(Paragraph(mv.limitations_text, disclaimer_style))

    doc.build(elements)
    return buffer.getvalue()
