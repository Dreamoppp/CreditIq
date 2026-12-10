import csv
import io
from typing import Optional

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.api.deps import require_roles
from app.core.security import ROLE_ADMIN, ROLE_ANALYST, ROLE_AUDITOR
from app.database.session import get_db
from app.models.auth import User
from app.services.analytics_service import get_dashboard_overview, get_portfolio_analytics
from app.services.audit_service import record_audit_event

router = APIRouter(tags=["Dashboard & Portfolio Analytics"])


@router.get("/dashboard/overview")
def dashboard_overview(
    days: Optional[int] = Query(default=None, ge=1, le=3650),
    risk_category: Optional[str] = Query(default=None),
    _user: User = Depends(require_roles(ROLE_ADMIN, ROLE_ANALYST, ROLE_AUDITOR)),
    db: Session = Depends(get_db),
):
    return get_dashboard_overview(db, days=days, risk_category=risk_category)


@router.get("/analytics/portfolio")
def portfolio_analytics(
    risk_category: Optional[str] = Query(default=None),
    loan_purpose: Optional[str] = Query(default=None),
    min_income: Optional[float] = Query(default=None, ge=0),
    max_income: Optional[float] = Query(default=None, ge=0),
    date_from: Optional[str] = Query(default=None),
    date_to: Optional[str] = Query(default=None),
    sort_by: str = Query(default="predicted_at"),
    sort_dir: str = Query(default="desc"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=15, ge=1, le=100),
    _user: User = Depends(require_roles(ROLE_ADMIN, ROLE_ANALYST, ROLE_AUDITOR)),
    db: Session = Depends(get_db),
):
    return get_portfolio_analytics(
        db,
        risk_category=risk_category,
        loan_purpose=loan_purpose,
        min_income=min_income,
        max_income=max_income,
        date_from=date_from,
        date_to=date_to,
        sort_by=sort_by,
        sort_dir=sort_dir,
        page=page,
        page_size=page_size,
    )


@router.get("/analytics/portfolio/export")
def export_portfolio_csv(
    request: Request,
    risk_category: Optional[str] = Query(default=None),
    loan_purpose: Optional[str] = Query(default=None),
    current_user: User = Depends(require_roles(ROLE_ADMIN, ROLE_ANALYST, ROLE_AUDITOR)),
    db: Session = Depends(get_db),
):
    data = get_portfolio_analytics(
        db,
        risk_category=risk_category,
        loan_purpose=loan_purpose,
        page=1,
        page_size=5000,
    )
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        [
            "assessment_reference",
            "annual_income",
            "loan_amount",
            "debt_to_income_ratio",
            "credit_utilization",
            "loan_purpose",
            "predicted_default_probability",
            "risk_category",
            "observed_default_label",
            "model_version",
            "predicted_at",
        ]
    )
    for item in data["table"]["items"]:
        writer.writerow(
            [
                item["assessment_reference"],
                item["annual_income"],
                item["loan_amount"],
                item["debt_to_income_ratio"],
                item["credit_utilization"],
                item["loan_purpose"],
                item["predicted_default_probability"],
                item["risk_category"],
                "" if item["observed_default_label"] is None else item["observed_default_label"],
                item["model_version"],
                item["predicted_at"],
            ]
        )
    record_audit_event(
        db,
        actor_id=current_user.id,
        actor_email=current_user.email,
        action="portfolio.csv_exported",
        resource_type="portfolio",
        ip_address=request.client.host if request.client else None,
        details={"row_count": len(data["table"]["items"])},
        commit=True,
    )
    buf.seek(0)
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=creditiq_portfolio_analytics.csv"},
    )
