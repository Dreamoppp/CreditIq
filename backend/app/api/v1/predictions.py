import csv
from datetime import datetime, timezone
import io
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.api.deps import enforce_rate_limit, get_current_user, require_roles
from app.core.security import ROLE_ADMIN, ROLE_ANALYST, ROLE_AUDITOR
from app.database.session import get_db
from app.models.assessment import Applicant, Assessment, PredictionResult, ReviewNote
from app.models.auth import User
from app.models.ml import ModelVersion
from app.schemas.prediction import (
    ApplicantInput,
    AssessmentDetailResponse,
    AssessmentListResponse,
    AssessmentSummaryItem,
    ExplanationResponse,
    ObservedOutcomeUpdate,
    PredictionResponse,
    ReviewNoteCreate,
    ReviewNoteResponse,
    ShapContributionItem,
)
from app.services.audit_service import record_audit_event
from app.services.prediction_service import EDUCATIONAL_DISCLAIMER, run_single_assessment
from ml.explainability.shap_explainer import EXPLANATION_SCALE
from ml.features.contract import FEATURE_LABELS

router = APIRouter(prefix="/predictions", tags=["Predictions & Assessments"])


def _parse_date(date_str: Optional[str], end_of_day: bool = False) -> Optional[datetime]:
    if not date_str:
        return None
    dt = datetime.fromisoformat(date_str.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    if end_of_day and len(date_str) <= 10:
        dt = dt.replace(hour=23, minute=59, second=59)
    return dt


def _get_assessment_or_404(db: Session, assessment_id: int) -> Assessment:
    assessment = db.scalar(
        select(Assessment)
        .options(
            joinedload(Assessment.applicant),
            joinedload(Assessment.prediction).joinedload(PredictionResult.model_version),
            joinedload(Assessment.prediction).joinedload(PredictionResult.explanations),
            joinedload(Assessment.review_notes).joinedload(ReviewNote.author),
        )
        .where(Assessment.id == assessment_id)
    )
    if assessment is None or assessment.prediction is None:
        raise HTTPException(status_code=404, detail="Assessment not found.")
    return assessment


@router.post(
    "",
    response_model=PredictionResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(enforce_rate_limit)],
)
def create_prediction(
    payload: ApplicantInput,
    request: Request,
    current_user: User = Depends(require_roles(ROLE_ADMIN, ROLE_ANALYST)),
    db: Session = Depends(get_db),
) -> PredictionResponse:
    ip = request.client.host if request.client else None
    return run_single_assessment(db, payload, current_user, ip_address=ip, source="single")


@router.get("", response_model=AssessmentListResponse)
def list_predictions(
    search: Optional[str] = Query(default=None),
    risk_category: Optional[str] = Query(default=None),
    model_version_id: Optional[int] = Query(default=None),
    date_from: Optional[str] = Query(default=None),
    date_to: Optional[str] = Query(default=None),
    sort_by: str = Query(default="predicted_at"),
    sort_dir: str = Query(default="desc"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=15, ge=1, le=100),
    _current_user: User = Depends(require_roles(ROLE_ADMIN, ROLE_ANALYST, ROLE_AUDITOR)),
    db: Session = Depends(get_db),
) -> AssessmentListResponse:
    stmt = (
        select(Assessment)
        .join(Assessment.applicant)
        .join(Assessment.prediction)
        .join(PredictionResult.model_version)
        .options(
            joinedload(Assessment.applicant),
            joinedload(Assessment.prediction).joinedload(PredictionResult.model_version),
        )
    )
    if risk_category and risk_category.lower() != "all":
        stmt = stmt.where(PredictionResult.risk_category == risk_category)
    if model_version_id is not None:
        stmt = stmt.where(PredictionResult.model_version_id == model_version_id)
    dt_from = _parse_date(date_from, end_of_day=False)
    dt_to = _parse_date(date_to, end_of_day=True)
    if dt_from:
        stmt = stmt.where(Assessment.created_at >= dt_from)
    if dt_to:
        stmt = stmt.where(Assessment.created_at <= dt_to)

    all_rows = list(db.scalars(stmt).unique().all())
    if search:
        q = search.strip().lower()
        all_rows = [
            a
            for a in all_rows
            if q in a.assessment_reference.lower()
            or (a.applicant.external_ref and q in a.applicant.external_ref.lower())
            or q in a.applicant.loan_purpose.lower()
            or q in a.prediction.risk_category.lower()
        ]

    sort_map = {
        "predicted_at": lambda a: a.prediction.predicted_at,
        "default_probability": lambda a: a.prediction.default_probability,
        "loan_amount": lambda a: a.applicant.loan_amount,
        "annual_income": lambda a: a.applicant.annual_income,
        "risk_category": lambda a: a.prediction.risk_category,
    }
    key_fn = sort_map.get(sort_by, sort_map["predicted_at"])
    all_rows.sort(key=key_fn, reverse=(sort_dir.lower() != "asc"))

    total = len(all_rows)
    start = (page - 1) * page_size
    page_items = all_rows[start : start + page_size]

    items = [
        AssessmentSummaryItem(
            assessment_id=a.id,
            assessment_reference=a.assessment_reference,
            external_ref=a.applicant.external_ref,
            annual_income=a.applicant.annual_income,
            loan_amount=a.applicant.loan_amount,
            loan_purpose=a.applicant.loan_purpose,
            debt_to_income_ratio=a.applicant.debt_to_income_ratio,
            default_probability=a.prediction.default_probability,
            risk_category=a.prediction.risk_category,
            model_version=a.prediction.model_version.version,
            model_name=a.prediction.model_version.model_name,
            human_review_status=a.human_review_status,
            observed_default_label=a.observed_default_label,
            predicted_at=a.prediction.predicted_at,
        )
        for a in page_items
    ]
    return AssessmentListResponse(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
        total_pages=max(1, (total + page_size - 1) // page_size),
    )


@router.get("/export/csv")
def export_predictions_csv(
    request: Request,
    risk_category: Optional[str] = Query(default=None),
    current_user: User = Depends(require_roles(ROLE_ADMIN, ROLE_ANALYST, ROLE_AUDITOR)),
    db: Session = Depends(get_db),
):
    stmt = (
        select(Assessment)
        .join(Assessment.applicant)
        .join(Assessment.prediction)
        .options(
            joinedload(Assessment.applicant),
            joinedload(Assessment.prediction).joinedload(PredictionResult.model_version),
        )
        .order_by(Assessment.created_at.desc())
    )
    if risk_category and risk_category.lower() != "all":
        stmt = stmt.where(PredictionResult.risk_category == risk_category)
    rows = list(db.scalars(stmt).unique().all())

    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        [
            "assessment_reference",
            "external_ref",
            "annual_income",
            "loan_amount",
            "loan_tenure_months",
            "interest_rate",
            "debt_to_income_ratio",
            "credit_utilization",
            "loan_purpose",
            "default_probability",
            "risk_category",
            "model_name",
            "model_version",
            "human_review_status",
            "observed_default_label",
            "predicted_at",
        ]
    )
    for a in rows:
        writer.writerow(
            [
                a.assessment_reference,
                a.applicant.external_ref or "",
                a.applicant.annual_income,
                a.applicant.loan_amount,
                a.applicant.loan_tenure_months,
                a.applicant.interest_rate,
                a.applicant.debt_to_income_ratio,
                a.applicant.credit_utilization,
                a.applicant.loan_purpose,
                a.prediction.default_probability,
                a.prediction.risk_category,
                a.prediction.model_version.model_name,
                a.prediction.model_version.version,
                a.human_review_status,
                "" if a.observed_default_label is None else a.observed_default_label,
                a.prediction.predicted_at.isoformat(),
            ]
        )

    ip = request.client.host if request.client else None
    record_audit_event(
        db,
        actor_id=current_user.id,
        actor_email=current_user.email,
        action="report.csv_exported",
        resource_type="assessment_history",
        ip_address=ip,
        details={"row_count": len(rows), "risk_category": risk_category or "all"},
        commit=True,
    )

    buf.seek(0)
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=creditiq_assessments_export.csv"},
    )


@router.get("/{assessment_id}", response_model=AssessmentDetailResponse)
def get_prediction_detail(
    assessment_id: int,
    _current_user: User = Depends(require_roles(ROLE_ADMIN, ROLE_ANALYST, ROLE_AUDITOR)),
    db: Session = Depends(get_db),
) -> AssessmentDetailResponse:
    a = _get_assessment_or_404(db, assessment_id)
    pred = a.prediction
    mv = pred.model_version
    app = a.applicant

    exps = [
        ShapContributionItem(
            feature_name=e.feature_name,
            display_name=FEATURE_LABELS.get(e.feature_name, e.feature_name),
            feature_value=e.feature_value,
            shap_value=e.shap_value,
            base_value=e.base_value,
            explanation_scale=e.explanation_scale,
            contribution_direction=e.contribution_direction,
            rank=e.rank,
        )
        for e in pred.explanations
    ]
    top_pos = [i for i in exps if i.shap_value > 0][:2]
    top_neg = [i for i in exps if i.shap_value < 0][:2]
    base_val = exps[0].base_value if exps else 0.0
    summary = (
        f"Starting from baseline portfolio probability {base_val*100:.1f}%, "
        f"estimated default probability is {pred.default_probability*100:.1f}%. "
        f"Top risk drivers: {', '.join(i.display_name for i in top_pos) or 'none'}. "
        f"Top mitigating factors: {', '.join(i.display_name for i in top_neg) or 'none'}."
    )

    pred_resp = PredictionResponse(
        assessment_id=a.id,
        assessment_reference=a.assessment_reference,
        default_probability=pred.default_probability,
        risk_category=pred.risk_category,
        threshold_low=pred.threshold_low,
        threshold_high=pred.threshold_high,
        computed_ratios=pred.computed_ratios_json,
        top_risk_factors=exps[:5],
        explanation_summary=summary,
        explanation_scale=exps[0].explanation_scale if exps else EXPLANATION_SCALE,
        model_version_id=mv.id,
        model_name=mv.model_name,
        model_version=mv.version,
        model_algorithm=mv.algorithm,
        model_limitations=mv.limitations_text,
        human_review_status=a.human_review_status,
        educational_disclaimer=EDUCATIONAL_DISCLAIMER,
        latency_ms=pred.latency_ms,
        predicted_at=pred.predicted_at,
    )

    notes = [
        ReviewNoteResponse(
            id=n.id,
            author_email=n.author.email if n.author else "unknown",
            decision_recommendation=n.decision_recommendation,
            note_text=n.note_text,
            created_at=n.created_at,
        )
        for n in a.review_notes
    ]

    return AssessmentDetailResponse(
        assessment_id=a.id,
        assessment_reference=a.assessment_reference,
        applicant={
            "external_ref": app.external_ref,
            "annual_income": app.annual_income,
            "employment_duration_years": app.employment_duration_years,
            "loan_amount": app.loan_amount,
            "loan_tenure_months": app.loan_tenure_months,
            "interest_rate": app.interest_rate,
            "existing_debt": app.existing_debt,
            "debt_to_income_ratio": app.debt_to_income_ratio,
            "credit_utilization": app.credit_utilization,
            "credit_history_years": app.credit_history_years,
            "missed_payments_count": app.missed_payments_count,
            "previous_defaults_count": app.previous_defaults_count,
            "loan_purpose": app.loan_purpose,
            "home_ownership": app.home_ownership,
        },
        prediction=pred_resp,
        review_notes=notes,
        observed_default_label=a.observed_default_label,
        created_at=a.created_at,
    )


@router.get("/{assessment_id}/explanation", response_model=ExplanationResponse)
def get_prediction_explanation(
    assessment_id: int,
    _current_user: User = Depends(require_roles(ROLE_ADMIN, ROLE_ANALYST, ROLE_AUDITOR)),
    db: Session = Depends(get_db),
) -> ExplanationResponse:
    a = _get_assessment_or_404(db, assessment_id)
    pred = a.prediction
    mv = pred.model_version
    exps = [
        ShapContributionItem(
            feature_name=e.feature_name,
            display_name=FEATURE_LABELS.get(e.feature_name, e.feature_name),
            feature_value=e.feature_value,
            shap_value=e.shap_value,
            base_value=e.base_value,
            explanation_scale=e.explanation_scale,
            contribution_direction=e.contribution_direction,
            rank=e.rank,
        )
        for e in pred.explanations
    ]
    base_val = exps[0].base_value if exps else 0.0
    scale = exps[0].explanation_scale if exps else EXPLANATION_SCALE
    top_pos = [i for i in exps if i.shap_value > 0][:2]
    top_neg = [i for i in exps if i.shap_value < 0][:2]
    summary = (
        f"Baseline probability {base_val*100:.1f}% shifted to {pred.default_probability*100:.1f}%. "
        f"Risk-increasing factors: {', '.join(f'{i.display_name} (+{i.shap_value*100:.1f} pp)' for i in top_pos) or 'none'}. "
        f"Risk-reducing factors: {', '.join(f'{i.display_name} ({i.shap_value*100:.1f} pp)' for i in top_neg) or 'none'}."
    )
    return ExplanationResponse(
        assessment_id=a.id,
        assessment_reference=a.assessment_reference,
        default_probability=pred.default_probability,
        base_value=base_val,
        explanation_scale=scale,
        summary=summary,
        contributions=exps,
        model_name=mv.model_name,
        model_version=mv.version,
    )


@router.post("/{assessment_id}/notes", response_model=ReviewNoteResponse, status_code=201)
def add_review_note(
    assessment_id: int,
    payload: ReviewNoteCreate,
    request: Request,
    current_user: User = Depends(require_roles(ROLE_ADMIN, ROLE_ANALYST)),
    db: Session = Depends(get_db),
) -> ReviewNoteResponse:
    a = _get_assessment_or_404(db, assessment_id)
    note = ReviewNote(
        assessment_id=a.id,
        author_id=current_user.id,
        decision_recommendation=payload.decision_recommendation,
        note_text=payload.note_text.strip(),
    )
    a.human_review_status = payload.decision_recommendation
    db.add(note)
    record_audit_event(
        db,
        actor_id=current_user.id,
        actor_email=current_user.email,
        action="assessment.review_note_added",
        resource_type="assessment",
        resource_id=a.assessment_reference,
        ip_address=request.client.host if request.client else None,
        details={"recommendation": payload.decision_recommendation},
    )
    db.commit()
    db.refresh(note)
    return ReviewNoteResponse(
        id=note.id,
        author_email=current_user.email,
        decision_recommendation=note.decision_recommendation,
        note_text=note.note_text,
        created_at=note.created_at,
    )


@router.patch("/{assessment_id}/outcome")
def record_observed_outcome(
    assessment_id: int,
    payload: ObservedOutcomeUpdate,
    request: Request,
    current_user: User = Depends(require_roles(ROLE_ADMIN, ROLE_ANALYST)),
    db: Session = Depends(get_db),
):
    a = _get_assessment_or_404(db, assessment_id)
    a.observed_default_label = payload.observed_default_label
    record_audit_event(
        db,
        actor_id=current_user.id,
        actor_email=current_user.email,
        action="assessment.observed_outcome_recorded",
        resource_type="assessment",
        resource_id=a.assessment_reference,
        ip_address=request.client.host if request.client else None,
        details={"observed_default_label": payload.observed_default_label},
    )
    db.commit()
    return {"assessment_id": a.id, "observed_default_label": a.observed_default_label}
