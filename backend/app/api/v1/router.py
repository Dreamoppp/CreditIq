from fastapi import APIRouter

from app.api.v1 import analytics, auth, batches, governance, models_api, monitoring, predictions, reports, users

api_v1_router = APIRouter(prefix="/api/v1")
api_v1_router.include_router(auth.router)
api_v1_router.include_router(users.router)
api_v1_router.include_router(analytics.router)
api_v1_router.include_router(predictions.router)
api_v1_router.include_router(batches.router)
api_v1_router.include_router(models_api.router)
api_v1_router.include_router(monitoring.router)
api_v1_router.include_router(reports.router)
api_v1_router.include_router(governance.router)
