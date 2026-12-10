import csv
from datetime import datetime, timezone
import io
from typing import Optional
import uuid

from fastapi import HTTPException, status
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings
from app.database.session import SessionLocal
from app.models.auth import User
from app.models.batch import BatchJob, BatchRecord
from app.models.governance import ApplicationSetting
from app.schemas.batch import BatchPreviewResponse, BatchPreviewRow
from app.schemas.prediction import ApplicantInput
from app.services.audit_service import record_audit_event
from app.services.prediction_service import run_single_assessment


REQUIRED_CSV_COLUMNS = [
    "annual_income",
    "loan_amount",
    "loan_tenure_months",
    "interest_rate",
    "existing_debt",
    "credit_history_years",
    "missed_payments_count",
    "previous_defaults_count",
    "loan_purpose",
]


def _get_batch_limits(db: Session) -> tuple[int, int]:
    settings = get_settings()
    row = db.scalar(select(ApplicationSetting).where(ApplicationSetting.key == "batch_limits"))
    if row and isinstance(row.value_json, dict):
        max_mb = int(row.value_json.get("max_file_size_mb", settings.upload_max_size_mb))
        max_rows = int(row.value_json.get("max_rows", 5000))
        return max_mb, max_rows
    return settings.upload_max_size_mb, 5000


def _coerce_optional_float(val: str | None) -> Optional[float]:
    if val is None or str(val).strip() == "":
        return None
    return float(str(val).strip())


def _parse_csv_rows(content: bytes, filename: str, db: Session) -> tuple[list[str], list[str], list[dict]]:
    if not filename.lower().endswith(".csv"):
        raise HTTPException(status_code=400, detail="Only .csv files are supported for batch prediction.")

    max_mb, max_rows = _get_batch_limits(db)
    if len(content) == 0:
        raise HTTPException(status_code=400, detail="Uploaded CSV file is empty.")
    if len(content) > max_mb * 1024 * 1024:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"CSV file exceeds maximum size limit of {max_mb} MB.",
        )

    try:
        decoded = content.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise HTTPException(status_code=400, detail="CSV file must be UTF-8 encoded.")

    reader = csv.DictReader(io.StringIO(decoded))
    if not reader.fieldnames:
        raise HTTPException(status_code=400, detail="CSV file has no header row.")

    columns = [c.strip() for c in reader.fieldnames if c is not None]
    missing_cols = [c for c in REQUIRED_CSV_COLUMNS if c not in columns]
    rows = list(reader)
    if len(rows) == 0:
        raise HTTPException(status_code=400, detail="CSV file contains header only and zero data rows.")
    if len(rows) > max_rows:
        raise HTTPException(status_code=400, detail=f"CSV exceeds maximum row limit of {max_rows} rows.")

    cleaned_rows = []
    for raw_row in rows:
        cleaned_rows.append({(k.strip() if k else ""): (v.strip() if isinstance(v, str) else v) for k, v in raw_row.items()})
    return columns, missing_cols, cleaned_rows


def _validate_single_csv_row(raw: dict) -> tuple[Optional[ApplicantInput], list[str]]:
    try:
        payload = ApplicantInput(
            external_ref=raw.get("external_ref") or None,
            annual_income=float(raw["annual_income"]),
            employment_duration_years=_coerce_optional_float(raw.get("employment_duration_years")),
            loan_amount=float(raw["loan_amount"]),
            loan_tenure_months=int(float(raw["loan_tenure_months"])),
            interest_rate=float(raw["interest_rate"]),
            existing_debt=float(raw["existing_debt"]),
            debt_to_income_ratio=_coerce_optional_float(raw.get("debt_to_income_ratio")),
            credit_utilization=_coerce_optional_float(raw.get("credit_utilization")),
            credit_history_years=float(raw["credit_history_years"]),
            missed_payments_count=int(float(raw["missed_payments_count"])),
            previous_defaults_count=int(float(raw["previous_defaults_count"])),
            loan_purpose=str(raw["loan_purpose"]),
            home_ownership=str(raw.get("home_ownership") or "rent"),
        )
        return payload, []
    except KeyError as ke:
        return None, [f"Missing required column value: {ke}"]
    except ValueError as ve:
        if isinstance(ve, ValidationError):
            msgs = [f"{'.'.join(str(x) for x in e['loc'])}: {e['msg']}" for e in ve.errors()]
            return None, msgs
        return None, [str(ve)]


def preview_batch_csv(content: bytes, filename: str, db: Session) -> BatchPreviewResponse:
    columns, missing_cols, rows = _parse_csv_rows(content, filename, db)
    preview_items: list[BatchPreviewRow] = []
    valid_count = 0
    invalid_count = 0

    for idx, row in enumerate(rows, start=1):
        parsed, errors = _validate_single_csv_row(row) if not missing_cols else (None, [f"Missing columns: {', '.join(missing_cols)}"])
        is_valid = parsed is not None
        if is_valid:
            valid_count += 1
        else:
            invalid_count += 1
        if idx <= 25:
            preview_items.append(
                BatchPreviewRow(
                    row_number=idx,
                    valid=is_valid,
                    errors=errors,
                    payload=row,
                )
            )

    return BatchPreviewResponse(
        filename=filename,
        file_size_bytes=len(content),
        total_rows=len(rows),
        valid_rows=valid_count,
        invalid_rows=invalid_count,
        columns_present=columns,
        missing_columns=missing_cols,
        preview_rows=preview_items,
    )


def create_batch_job(
    db: Session,
    content: bytes,
    filename: str,
    actor: User,
    ip_address: Optional[str],
) -> tuple[BatchJob, list[dict]]:
    columns, missing_cols, rows = _parse_csv_rows(content, filename, db)
    if missing_cols:
        raise HTTPException(
            status_code=400,
            detail=f"CSV is missing required schema columns: {', '.join(missing_cols)}",
        )

    job_ref = f"BATCH-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}"
    job = BatchJob(
        job_reference=job_ref,
        filename=filename,
        file_size_bytes=len(content),
        status="queued",
        total_rows=len(rows),
        processed_rows=0,
        failed_rows=0,
        created_by=actor.id,
    )
    db.add(job)
    db.flush()

    record_audit_event(
        db,
        actor_id=actor.id,
        actor_email=actor.email,
        action="batch.uploaded",
        resource_type="batch_job",
        resource_id=job_ref,
        ip_address=ip_address,
        details={"filename": filename, "total_rows": len(rows), "file_size_bytes": len(content)},
    )
    db.commit()
    db.refresh(job)
    return job, rows


def process_batch_job_background(job_id: int, rows: list[dict], actor_id: int, session_factory: Optional[sessionmaker] = None) -> None:
    factory = session_factory or SessionLocal
    db = factory()
    try:
        job = db.scalar(select(BatchJob).where(BatchJob.id == job_id))
        actor = db.scalar(select(User).where(User.id == actor_id))
        if job is None or actor is None:
            return

        job.status = "processing"
        db.commit()

        processed = 0
        failed = 0

        for idx, raw in enumerate(rows, start=1):
            parsed, errors = _validate_single_csv_row(raw)
            if parsed is None:
                failed += 1
                db.add(
                    BatchRecord(
                        batch_job_id=job.id,
                        row_number=idx,
                        status="failed",
                        raw_payload_json=raw,
                        error_message="; ".join(errors),
                    )
                )
            else:
                try:
                    pred = run_single_assessment(
                        db=db,
                        payload=parsed,
                        actor=actor,
                        batch_job_id=job.id,
                        source="batch",
                        commit=False,
                    )
                    processed += 1
                    db.add(
                        BatchRecord(
                            batch_job_id=job.id,
                            row_number=idx,
                            status="processed",
                            raw_payload_json=raw,
                            assessment_id=pred.assessment_id,
                        )
                    )
                except Exception as exc:
                    failed += 1
                    db.add(
                        BatchRecord(
                            batch_job_id=job.id,
                            row_number=idx,
                            status="failed",
                            raw_payload_json=raw,
                            error_message=str(exc),
                        )
                    )

            job.processed_rows = processed
            job.failed_rows = failed
            if idx % 20 == 0:
                db.commit()

        job.processed_rows = processed
        job.failed_rows = failed
        job.status = "completed_with_errors" if failed > 0 and processed > 0 else ("failed" if processed == 0 else "completed")
        job.completed_at = datetime.now(timezone.utc)
        if failed > 0:
            job.error_summary = f"{failed} of {len(rows)} rows failed validation or inference."

        record_audit_event(
            db,
            actor_id=actor.id,
            actor_email=actor.email,
            action="batch.completed",
            resource_type="batch_job",
            resource_id=job.job_reference,
            details={"status": job.status, "processed_rows": processed, "failed_rows": failed},
        )
        db.commit()
    except Exception as exc:
        job = db.scalar(select(BatchJob).where(BatchJob.id == job_id))
        if job is not None:
            job.status = "failed"
            job.error_summary = f"Batch processing failed: {exc}"
            job.completed_at = datetime.now(timezone.utc)
            db.commit()
    finally:
        db.close()
