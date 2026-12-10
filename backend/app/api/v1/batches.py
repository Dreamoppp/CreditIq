import csv
import io

from fastapi import APIRouter, BackgroundTasks, Depends, File, HTTPException, Request, UploadFile, status
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload, sessionmaker

from app.api.deps import enforce_rate_limit, require_roles
from app.core.security import ROLE_ADMIN, ROLE_ANALYST, ROLE_AUDITOR
from app.database.session import get_db
from app.models.assessment import Assessment, PredictionResult
from app.models.auth import User
from app.models.batch import BatchJob, BatchRecord
from app.schemas.batch import BatchDetailResponse, BatchJobSummary, BatchPreviewResponse, BatchRecordResponse
from app.services.batch_service import create_batch_job, preview_batch_csv, process_batch_job_background

router = APIRouter(prefix="/batches", tags=["Batch Prediction"])


def _to_job_summary(job: BatchJob) -> BatchJobSummary:
    return BatchJobSummary(
        id=job.id,
        job_reference=job.job_reference,
        filename=job.filename,
        file_size_bytes=job.file_size_bytes,
        status=job.status,
        total_rows=job.total_rows,
        processed_rows=job.processed_rows,
        failed_rows=job.failed_rows,
        error_summary=job.error_summary,
        created_at=job.created_at,
        completed_at=job.completed_at,
    )


@router.post("/preview", response_model=BatchPreviewResponse, dependencies=[Depends(enforce_rate_limit)])
async def preview_batch(
    file: UploadFile = File(...),
    _user: User = Depends(require_roles(ROLE_ADMIN, ROLE_ANALYST)),
    db: Session = Depends(get_db),
) -> BatchPreviewResponse:
    content = await file.read()
    return preview_batch_csv(content, file.filename or "upload.csv", db)


@router.post("", response_model=BatchJobSummary, status_code=status.HTTP_202_ACCEPTED, dependencies=[Depends(enforce_rate_limit)])
async def upload_batch(
    background_tasks: BackgroundTasks,
    request: Request,
    file: UploadFile = File(...),
    current_user: User = Depends(require_roles(ROLE_ADMIN, ROLE_ANALYST)),
    db: Session = Depends(get_db),
) -> BatchJobSummary:
    content = await file.read()
    ip = request.client.host if request.client else None
    job, rows = create_batch_job(db, content, file.filename or "upload.csv", current_user, ip)
    session_factory = sessionmaker(bind=db.get_bind(), autoflush=False, autocommit=False, expire_on_commit=False)
    background_tasks.add_task(process_batch_job_background, job.id, rows, current_user.id, session_factory)
    return _to_job_summary(job)


@router.get("", response_model=list[BatchJobSummary])
def list_batches(
    _user: User = Depends(require_roles(ROLE_ADMIN, ROLE_ANALYST, ROLE_AUDITOR)),
    db: Session = Depends(get_db),
) -> list[BatchJobSummary]:
    jobs = db.scalars(select(BatchJob).order_by(BatchJob.created_at.desc()).limit(50)).all()
    return [_to_job_summary(j) for j in jobs]


@router.get("/{batch_id}", response_model=BatchDetailResponse)
def get_batch_detail(
    batch_id: int,
    _user: User = Depends(require_roles(ROLE_ADMIN, ROLE_ANALYST, ROLE_AUDITOR)),
    db: Session = Depends(get_db),
) -> BatchDetailResponse:
    job = db.scalar(select(BatchJob).where(BatchJob.id == batch_id))
    if job is None:
        raise HTTPException(status_code=404, detail="Batch job not found.")

    records = db.scalars(
        select(BatchRecord).where(BatchRecord.batch_job_id == job.id).order_by(BatchRecord.row_number)
    ).all()

    assessments = db.scalars(
        select(Assessment)
        .options(joinedload(Assessment.applicant), joinedload(Assessment.prediction))
        .where(Assessment.batch_job_id == job.id)
        .order_by(Assessment.id)
    ).unique().all()

    results_preview = [
        {
            "assessment_id": a.id,
            "assessment_reference": a.assessment_reference,
            "external_ref": a.applicant.external_ref,
            "annual_income": a.applicant.annual_income,
            "loan_amount": a.applicant.loan_amount,
            "loan_purpose": a.applicant.loan_purpose,
            "default_probability": a.prediction.default_probability if a.prediction else None,
            "risk_category": a.prediction.risk_category if a.prediction else None,
        }
        for a in assessments[:100]
    ]

    return BatchDetailResponse(
        job=_to_job_summary(job),
        records=[
            BatchRecordResponse(
                id=r.id,
                row_number=r.row_number,
                status=r.status,
                error_message=r.error_message,
                assessment_id=r.assessment_id,
                raw_payload=r.raw_payload_json,
            )
            for r in records[:200]
        ],
        results_preview=results_preview,
    )


@router.get("/{batch_id}/download")
def download_batch_results(
    batch_id: int,
    _user: User = Depends(require_roles(ROLE_ADMIN, ROLE_ANALYST, ROLE_AUDITOR)),
    db: Session = Depends(get_db),
):
    job = db.scalar(select(BatchJob).where(BatchJob.id == batch_id))
    if job is None:
        raise HTTPException(status_code=404, detail="Batch job not found.")

    assessments = db.scalars(
        select(Assessment)
        .options(
            joinedload(Assessment.applicant),
            joinedload(Assessment.prediction).joinedload(PredictionResult.model_version),
        )
        .where(Assessment.batch_job_id == job.id)
        .order_by(Assessment.id)
    ).unique().all()

    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        [
            "assessment_reference",
            "external_ref",
            "annual_income",
            "loan_amount",
            "loan_purpose",
            "debt_to_income_ratio",
            "default_probability",
            "risk_category",
            "model_name",
            "model_version",
            "predicted_at",
        ]
    )
    for a in assessments:
        if not a.prediction:
            continue
        writer.writerow(
            [
                a.assessment_reference,
                a.applicant.external_ref or "",
                a.applicant.annual_income,
                a.applicant.loan_amount,
                a.applicant.loan_purpose,
                a.applicant.debt_to_income_ratio,
                a.prediction.default_probability,
                a.prediction.risk_category,
                a.prediction.model_version.model_name,
                a.prediction.model_version.version,
                a.prediction.predicted_at.isoformat(),
            ]
        )

    buf.seek(0)
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename={job.job_reference}_results.csv"},
    )


@router.get("/{batch_id}/errors")
def download_batch_errors(
    batch_id: int,
    _user: User = Depends(require_roles(ROLE_ADMIN, ROLE_ANALYST, ROLE_AUDITOR)),
    db: Session = Depends(get_db),
):
    job = db.scalar(select(BatchJob).where(BatchJob.id == batch_id))
    if job is None:
        raise HTTPException(status_code=404, detail="Batch job not found.")

    failed = db.scalars(
        select(BatchRecord)
        .where(BatchRecord.batch_job_id == job.id, BatchRecord.status == "failed")
        .order_by(BatchRecord.row_number)
    ).all()

    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["row_number", "error_message", "raw_payload"])
    for rec in failed:
        writer.writerow([rec.row_number, rec.error_message or "", rec.raw_payload_json])

    buf.seek(0)
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename={job.job_reference}_failed_rows.csv"},
    )
