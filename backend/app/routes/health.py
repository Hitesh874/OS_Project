"""
AI-OS Doctor - Health Check Route
Public diagnostic endpoint for uptime monitors and load balancers.
"""

import datetime
from fastapi import APIRouter
from backend.app.core.config import settings
from backend.app.schemas.health import HealthCheckResponse

router = APIRouter(tags=["Health"])


@router.get("/health", response_model=HealthCheckResponse, summary="Service Health Check")
def health_check():
    """Returns application operational status and environment metadata."""
    now_utc = datetime.datetime.now(datetime.timezone.utc).isoformat()
    return HealthCheckResponse(
        status="healthy",
        app_name=settings.APP_NAME,
        environment=settings.APP_ENV,
        timestamp=now_utc,
        version="1.0.0",
    )

