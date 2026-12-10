from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel


class BatchPreviewRow(BaseModel):
    row_number: int
    valid: bool
    errors: list[str]
    payload: dict[str, Any]


class BatchPreviewResponse(BaseModel):
    filename: str
    file_size_bytes: int
    total_rows: int
    valid_rows: int
    invalid_rows: int
    columns_present: list[str]
    missing_columns: list[str]
    preview_rows: list[BatchPreviewRow]


class BatchRecordResponse(BaseModel):
    id: int
    row_number: int
    status: str
    error_message: Optional[str]
    assessment_id: Optional[int]
    raw_payload: dict[str, Any]


class BatchJobSummary(BaseModel):
    id: int
    job_reference: str
    filename: str
    file_size_bytes: int
    status: str
    total_rows: int
    processed_rows: int
    failed_rows: int
    error_summary: Optional[str]
    created_at: datetime
    completed_at: Optional[datetime]


class BatchDetailResponse(BaseModel):
    job: BatchJobSummary
    records: list[BatchRecordResponse]
    results_preview: list[dict[str, Any]]
