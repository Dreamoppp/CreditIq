from collections import defaultdict
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

from sqlalchemy import select, text
from sqlalchemy.orm import Session, joinedload

from app.core.rate_limiter import rate_limiter
from app.models.assessment import Applicant, Assessment, PredictionResult
from app.models.ml import ModelVersion


def _parse_iso_dt(value: Optional[str], end_of_day: bool = False) -> Optional[datetime]:
    if not value:
        return None
    dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    if end_of_day and len(value) <= 10:
        dt = dt.replace(hour=23, minute=59, second=59)
    return dt


def _fetch_assessment_rows(
    db: Session,
    *,
    days: Optional[int] = None,
    risk_category: Optional[str] = None,
    loan_purpose: Optional[str] = None,
    min_income: Optional[float] = None,
    max_income: Optional[float] = None,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
) -> list[Assessment]:
    stmt = (
        select(Assessment)
        .join(Assessment.applicant)
        .join(Assessment.prediction)
        .options(
            joinedload(Assessment.applicant),
            joinedload(Assessment.prediction).joinedload(PredictionResult.model_version),
        )
    )
    if days is not None and days > 0:
        cutoff = datetime.now(timezone.utc) - timedelta(days=days)
        stmt = stmt.where(Assessment.created_at >= cutoff)
    dt_from = _parse_iso_dt(date_from, end_of_day=False)
    dt_to = _parse_iso_dt(date_to, end_of_day=True)
    if dt_from is not None:
        stmt = stmt.where(Assessment.created_at >= dt_from)
    if dt_to is not None:
        stmt = stmt.where(Assessment.created_at <= dt_to)
    if risk_category and risk_category.lower() != "all":
        stmt = stmt.where(PredictionResult.risk_category == risk_category)
    if loan_purpose and loan_purpose.lower() != "all":
        stmt = stmt.where(Applicant.loan_purpose == loan_purpose.lower())
    if min_income is not None:
        stmt = stmt.where(Applicant.annual_income >= min_income)
    if max_income is not None:
        stmt = stmt.where(Applicant.annual_income <= max_income)

    stmt = stmt.order_by(Assessment.created_at.desc())
    return list(db.scalars(stmt).unique().all())


def get_dashboard_overview(
    db: Session,
    *,
    days: Optional[int] = None,
    risk_category: Optional[str] = None,
) -> dict[str, Any]:
    rows = _fetch_assessment_rows(db, days=days, risk_category=risk_category)
    total = len(rows)

    risk_counts = {"Low": 0, "Medium": 0, "High": 0}
    risk_exposure = {"Low": 0.0, "Medium": 0.0, "High": 0.0}
    probs: list[float] = []
    total_exposure = 0.0
    monthly_buckets: dict[str, dict[str, Any]] = defaultdict(lambda: {"count": 0, "prob_sum": 0.0, "exposure": 0.0, "high_risk": 0})

    for a in rows:
        pred = a.prediction
        app = a.applicant
        if pred is None or app is None:
            continue
        cat = pred.risk_category
        risk_counts[cat] = risk_counts.get(cat, 0) + 1
        risk_exposure[cat] = risk_exposure.get(cat, 0.0) + float(app.loan_amount)
        probs.append(float(pred.default_probability))
        total_exposure += float(app.loan_amount)

        month_key = pred.predicted_at.strftime("%Y-%m")
        monthly_buckets[month_key]["count"] += 1
        monthly_buckets[month_key]["prob_sum"] += float(pred.default_probability)
        monthly_buckets[month_key]["exposure"] += float(app.loan_amount)
        if cat == "High":
            monthly_buckets[month_key]["high_risk"] += 1

    avg_pd = round(sum(probs) / len(probs), 4) if probs else 0.0
    monthly_trends = [
        {
            "month": m,
            "assessments": b["count"],
            "avg_default_probability": round(b["prob_sum"] / b["count"], 4),
            "loan_exposure": round(b["exposure"], 2),
            "high_risk_count": b["high_risk"],
        }
        for m, b in sorted(monthly_buckets.items())
    ]

    recent = []
    for a in rows[:8]:
        pred = a.prediction
        app = a.applicant
        if pred is None or app is None:
            continue
        recent.append(
            {
                "assessment_id": a.id,
                "assessment_reference": a.assessment_reference,
                "loan_amount": float(app.loan_amount),
                "annual_income": float(app.annual_income),
                "loan_purpose": app.loan_purpose,
                "default_probability": float(pred.default_probability),
                "risk_category": pred.risk_category,
                "model_version": f"{pred.model_version.model_name} v{pred.model_version.version}",
                "human_review_status": a.human_review_status,
                "predicted_at": pred.predicted_at.isoformat(),
            }
        )

    active_mv = db.scalar(select(ModelVersion).where(ModelVersion.is_active.is_(True)))
    db_ok = True
    try:
        db.execute(text("SELECT 1"))
    except Exception:
        db_ok = False

    return {
        "kpis": {
            "total_assessments": total,
            "average_predicted_pd": avg_pd,
            "low_risk_count": risk_counts["Low"],
            "medium_risk_count": risk_counts["Medium"],
            "high_risk_count": risk_counts["High"],
            "assessed_loan_exposure": round(total_exposure, 2),
        },
        "risk_distribution": [
            {"category": k, "count": risk_counts[k], "exposure": round(risk_exposure[k], 2)}
            for k in ["Low", "Medium", "High"]
        ],
        "monthly_trends": monthly_trends,
        "recent_assessments": recent,
        "active_model": (
            {
                "id": active_mv.id,
                "model_name": active_mv.model_name,
                "version": active_mv.version,
                "algorithm": active_mv.algorithm,
                "status": active_mv.status,
                "trained_at": active_mv.trained_at.isoformat(),
            }
            if active_mv
            else None
        ),
        "system_health": {
            "status": "healthy" if db_ok and active_mv is not None else "degraded",
            "database": "connected" if db_ok else "unreachable",
            "rate_limiter_backend": rate_limiter.backend_mode,
            "active_model_loaded": active_mv is not None,
        },
    }


def _bucket_count(values: list[float], bins: list[tuple[str, float, float]]) -> list[dict[str, Any]]:
    counts = {label: 0 for label, _, _ in bins}
    for v in values:
        for label, lo, hi in bins:
            if lo <= v < hi:
                counts[label] += 1
                break
    return [{"bucket": label, "count": counts[label]} for label, _, _ in bins]


def get_portfolio_analytics(
    db: Session,
    *,
    risk_category: Optional[str] = None,
    loan_purpose: Optional[str] = None,
    min_income: Optional[float] = None,
    max_income: Optional[float] = None,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
    sort_by: str = "predicted_at",
    sort_dir: str = "desc",
    page: int = 1,
    page_size: int = 15,
) -> dict[str, Any]:
    rows = _fetch_assessment_rows(
        db,
        risk_category=risk_category,
        loan_purpose=loan_purpose,
        min_income=min_income,
        max_income=max_income,
        date_from=date_from,
        date_to=date_to,
    )

    incomes: list[float] = []
    dtis: list[float] = []
    loans: list[float] = []
    probs: list[float] = []
    observed_labels: list[int] = []

    risk_breakdown = {k: {"category": k, "count": 0, "exposure": 0.0, "prob_sum": 0.0} for k in ["Low", "Medium", "High"]}
    purpose_map: dict[str, dict[str, Any]] = defaultdict(
        lambda: {"loan_purpose": "", "count": 0, "exposure": 0.0, "prob_sum": 0.0, "observed_defaults": 0, "observed_total": 0}
    )
    trend_map: dict[str, dict[str, Any]] = defaultdict(
        lambda: {"period": "", "count": 0, "prob_sum": 0.0, "exposure": 0.0, "observed_defaults": 0, "observed_total": 0}
    )

    table_records: list[dict[str, Any]] = []
    for a in rows:
        app = a.applicant
        pred = a.prediction
        if app is None or pred is None:
            continue

        inc = float(app.annual_income)
        dti = float(app.debt_to_income_ratio)
        loan_amt = float(app.loan_amount)
        prob = float(pred.default_probability)
        cat = pred.risk_category

        incomes.append(inc)
        dtis.append(dti)
        loans.append(loan_amt)
        probs.append(prob)
        if a.observed_default_label is not None:
            observed_labels.append(int(a.observed_default_label))

        rb = risk_breakdown[cat]
        rb["count"] += 1
        rb["exposure"] += loan_amt
        rb["prob_sum"] += prob

        pm = purpose_map[app.loan_purpose]
        pm["loan_purpose"] = app.loan_purpose
        pm["count"] += 1
        pm["exposure"] += loan_amt
        pm["prob_sum"] += prob
        if a.observed_default_label is not None:
            pm["observed_total"] += 1
            pm["observed_defaults"] += int(a.observed_default_label)

        period = pred.predicted_at.strftime("%Y-%m")
        tm = trend_map[period]
        tm["period"] = period
        tm["count"] += 1
        tm["prob_sum"] += prob
        tm["exposure"] += loan_amt
        if a.observed_default_label is not None:
            tm["observed_total"] += 1
            tm["observed_defaults"] += int(a.observed_default_label)

        table_records.append(
            {
                "assessment_id": a.id,
                "assessment_reference": a.assessment_reference,
                "annual_income": inc,
                "loan_amount": loan_amt,
                "debt_to_income_ratio": dti,
                "credit_utilization": float(app.credit_utilization),
                "loan_purpose": app.loan_purpose,
                "predicted_default_probability": prob,
                "risk_category": cat,
                "observed_default_label": a.observed_default_label,
                "model_version": f"{pred.model_version.model_name} v{pred.model_version.version}",
                "predicted_at": pred.predicted_at.isoformat(),
            }
        )

    total_exposure = sum(loans)
    purpose_seg = []
    hhi = 0.0
    for p_item in purpose_map.values():
        share = (p_item["exposure"] / total_exposure) if total_exposure > 0 else 0.0
        hhi += share * share
        purpose_seg.append(
            {
                "loan_purpose": p_item["loan_purpose"],
                "count": p_item["count"],
                "exposure": round(p_item["exposure"], 2),
                "exposure_share_pct": round(share * 100.0, 2),
                "avg_predicted_pd": round(p_item["prob_sum"] / p_item["count"], 4),
                "observed_default_rate": (
                    round(p_item["observed_defaults"] / p_item["observed_total"], 4)
                    if p_item["observed_total"] > 0
                    else None
                ),
            }
        )
    purpose_seg.sort(key=lambda x: x["exposure"], reverse=True)

    sorted_loans_desc = sorted(loans, reverse=True)
    top_10_pct_n = max(1, int(len(sorted_loans_desc) * 0.10)) if sorted_loans_desc else 0
    top_10_exposure = sum(sorted_loans_desc[:top_10_pct_n]) if top_10_pct_n > 0 else 0.0

    pd_bins = [(f"{i*10}-{(i+1)*10}%", i * 0.1, (i + 1) * 0.1 + (0.001 if i == 9 else 0.0)) for i in range(10)]
    income_bins = [
        ("<$40k", 0.0, 40_000.0),
        ("$40k-$75k", 40_000.0, 75_000.0),
        ("$75k-$120k", 75_000.0, 120_000.0),
        ("$120k+", 120_000.0, 1e12),
    ]
    dti_bins = [
        ("<0.20", 0.0, 0.20),
        ("0.20-0.35", 0.20, 0.35),
        ("0.35-0.50", 0.35, 0.50),
        ("0.50+", 0.50, 100.0),
    ]
    loan_bins = [
        ("<$10k", 0.0, 10_000.0),
        ("$10k-$25k", 10_000.0, 25_000.0),
        ("$25k-$50k", 25_000.0, 50_000.0),
        ("$50k+", 50_000.0, 1e12),
    ]

    sort_key_map = {
        "predicted_at": lambda r: r["predicted_at"],
        "loan_amount": lambda r: r["loan_amount"],
        "annual_income": lambda r: r["annual_income"],
        "debt_to_income_ratio": lambda r: r["debt_to_income_ratio"],
        "predicted_default_probability": lambda r: r["predicted_default_probability"],
    }
    key_fn = sort_key_map.get(sort_by, sort_key_map["predicted_at"])
    table_records.sort(key=key_fn, reverse=(sort_dir.lower() != "asc"))

    total_records = len(table_records)
    start = max(0, (page - 1) * page_size)
    end = start + page_size

    return {
        "summary": {
            "total_records": total_records,
            "total_exposure": round(total_exposure, 2),
            "avg_predicted_pd": round(sum(probs) / len(probs), 4) if probs else 0.0,
            "avg_dti": round(sum(dtis) / len(dtis), 4) if dtis else 0.0,
            "observed_outcomes_count": len(observed_labels),
            "observed_historical_default_rate": (
                round(sum(observed_labels) / len(observed_labels), 4) if observed_labels else None
            ),
            "metric_distinction_note": (
                "Predicted Default Probability represents prospective model estimates; "
                "Observed Historical Default Rate is computed strictly from verified post-origination outcome labels when present."
            ),
        },
        "risk_category_breakdown": [
            {
                "category": k,
                "count": v["count"],
                "exposure": round(v["exposure"], 2),
                "avg_predicted_pd": round(v["prob_sum"] / v["count"], 4) if v["count"] > 0 else 0.0,
            }
            for k, v in risk_breakdown.items()
        ],
        "income_distribution": _bucket_count(incomes, income_bins),
        "dti_distribution": _bucket_count(dtis, dti_bins),
        "loan_amount_distribution": _bucket_count(loans, loan_bins),
        "default_probability_distribution": _bucket_count(probs, pd_bins),
        "risk_trends": [
            {
                "period": t["period"],
                "count": t["count"],
                "avg_predicted_pd": round(t["prob_sum"] / t["count"], 4),
                "exposure": round(t["exposure"], 2),
                "observed_default_rate": (
                    round(t["observed_defaults"] / t["observed_total"], 4) if t["observed_total"] > 0 else None
                ),
            }
            for t in sorted(trend_map.values(), key=lambda x: x["period"])
        ],
        "purpose_segmentation": purpose_seg,
        "concentration": {
            "purpose_hhi": round(hhi, 4),
            "top_purpose": purpose_seg[0]["loan_purpose"] if purpose_seg else None,
            "top_purpose_exposure_share_pct": purpose_seg[0]["exposure_share_pct"] if purpose_seg else 0.0,
            "top_10_pct_loans_exposure_share_pct": round((top_10_exposure / total_exposure) * 100.0, 2)
            if total_exposure > 0
            else 0.0,
        },
        "table": {
            "items": table_records[start:end],
            "total": total_records,
            "page": page,
            "page_size": page_size,
            "total_pages": max(1, (total_records + page_size - 1) // page_size),
        },
    }
