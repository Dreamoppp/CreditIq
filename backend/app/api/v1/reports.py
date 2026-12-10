import io

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.api.deps import require_roles
from app.core.security import ROLE_ADMIN, ROLE_ANALYST, ROLE_AUDITOR
from app.database.session import get_db
from app.models.assessment import Assessment, PredictionResult, ReviewNote
from app.models.auth import User
from app.services.audit_service import record_audit_event
from app.services.report_service import generate_assessment_pdf

router = APIRouter(prefix="/reports", tags=["Assessment Reports"])


@router.get("/{assessment_id}")
def download_assessment_pdf(
    assessment_id: int,
    request: Request,
    current_user: User = Depends(require_roles(ROLE_ADMIN, ROLE_ANALYST, ROLE_AUDITOR)),
    db: Session = Depends(get_db),
):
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

    pdf_bytes = generate_assessment_pdf(assessment)
    record_audit_event(
        db,
        actor_id=current_user.id,
        actor_email=current_user.email,
        action="report.pdf_exported",
        resource_type="assessment",
        resource_id=assessment.assessment_reference,
        ip_address=request.client.host if request.client else None,
        details={"assessment_id": assessment.id},
        commit=True,
    )
    return StreamingResponse(
        io.BytesIO(pdf_bytes),
        media_type="application/pdf",
        headers={
            "Content-Disposition": f"attachment; filename={assessment.assessment_reference}_report.pdf"
        },
    )
