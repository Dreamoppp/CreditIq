from contextlib import asynccontextmanager
from pathlib import Path
import sys

from fastapi import Depends, FastAPI, Response
from fastapi.middleware.cors import CORSMiddleware
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest
from sqlalchemy import text
from sqlalchemy.orm import Session

# Ensure monorepo root (containing `ml/`) is importable regardless of launch CWD
REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from app.api.v1.router import api_v1_router
from app.core.config import get_settings
from app.core.exceptions import register_exception_handlers
from app.core.logging import configure_logging
from app.core.rate_limiter import rate_limiter
from app.database.base import Base
from app.database.seed import seed_roles_and_settings
from app.database.session import SessionLocal, engine, get_db
from app.middleware.metrics_middleware import MODEL_AVAILABILITY_GAUGE, PrometheusMetricsMiddleware
from app.services.model_registry_service import load_active_model_bundle, sync_manifest_to_db

logger = configure_logging()
settings = get_settings()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        seed_roles_and_settings(db)
        sync_manifest_to_db(db)
        try:
            load_active_model_bundle(db)
        except Exception as exc:
            MODEL_AVAILABILITY_GAUGE.set(0)
            logger.warning("Active model not loaded on startup: %s", exc)
    finally:
        db.close()
    yield


app = FastAPI(
    title="CreditIQ API",
    description=(
        "AI-Powered Credit Risk & Financial Analytics Platform. "
        "Educational decision-support system only — does not make autonomous lending decisions."
    ),
    version=settings.app_version,
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.add_middleware(PrometheusMetricsMiddleware)
register_exception_handlers(app)
app.include_router(api_v1_router)


@app.get("/health", tags=["System"])
def health_check():
    return {
        "status": "ok",
        "service": settings.app_name,
        "version": settings.app_version,
    }


@app.get("/ready", tags=["System"])
def readiness_check(db: Session = Depends(get_db)):
    db_ready = False
    model_ready = False
    try:
        db.execute(text("SELECT 1"))
        db_ready = True
    except Exception:
        db_ready = False

    if db_ready:
        try:
            load_active_model_bundle(db)
            model_ready = True
        except Exception:
            model_ready = False

    ready = db_ready and model_ready
    status_code = 200 if ready else 503
    from fastapi.responses import JSONResponse
    return JSONResponse(
        status_code=status_code,
        content={
            "status": "ready" if ready else "not_ready",
            "database": "up" if db_ready else "down",
            "redis_or_rate_limiter": rate_limiter.backend_mode,
            "active_model_ready": model_ready,
        },
    )


@app.get("/metrics", tags=["System"])
def prometheus_metrics():
    return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)
