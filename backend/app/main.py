"""
AI-OS Doctor - FastAPI Application Factory
Initializes ASGI application, database tables, CORS middleware, API routers, and Web Dashboard.
"""

import os
import time
os.environ.setdefault("DISABLE_SQLALCHEMY_CEXT", "1")

from contextlib import asynccontextmanager
from pathlib import Path
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse

from backend.app.core.config import settings
from backend.app.core.logging_config import get_logger, setup_logging
from backend.app.database.session import init_db
from backend.app.routes import (
    health_router,
    metrics_router,
    ai_router,
    recovery_router,
    stress_lab_router,
    auth_router,
    devices_router,
    logs_router,
)

setup_logging(log_level="DEBUG" if settings.DEBUG else "INFO")
logger = get_logger("main")

STATIC_DASHBOARD_PATH = Path(__file__).resolve().parent / "static" / "index.html"


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application startup and shutdown lifecycle management."""
    logger.info("=" * 80)
    logger.info("  Starting %s Backend & Dashboard Engine", settings.APP_NAME)
    logger.info("  Environment  : %s", settings.APP_ENV)
    logger.info("  Database URL : %s", settings.DATABASE_URL)
    logger.info("  Live UI      : http://%s:%s/dashboard", settings.HOST, settings.PORT)
    logger.info("  Swagger Docs : http://%s:%s/docs", settings.HOST, settings.PORT)
    logger.info("=" * 80)

    # Initialize database tables
    try:
        init_db()
        logger.info("[+] Relational database schema verified and initialized.")
    except Exception as e:
        logger.exception("[-] Database initialization warning: %s", e)

    yield
    logger.info("[-] Shutting down AI-OS Doctor Backend Engine cleanly.")


def create_app() -> FastAPI:
    """Instantiates and configures the core FastAPI ASGI service."""
    app = FastAPI(
        title=f"{settings.APP_NAME} API",
        description=(
            "AI-Based Predictive Operating System Monitoring, Diagnosis & Self-Recovery Platform. "
            "Exposes high-frequency hardware telemetry ingestion, machine learning diagnostics, "
            "and real-time system health evaluation endpoints."
        ),
        version="1.0.0",
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
        lifespan=lifespan,
    )

    # 1. Cross-Origin Resource Sharing (CORS) Middleware
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins or ["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.middleware("http")
    async def log_requests_and_errors(request: Request, call_next):
        """Logs failed requests and captures unhandled exceptions cleanly."""
        start = time.perf_counter()
        try:
            response = await call_next(request)
        except Exception as exc:
            duration_ms = (time.perf_counter() - start) * 1000.0
            logger.exception(
                "Unhandled error on %s %s (%.1fms): %s",
                request.method,
                request.url.path,
                duration_ms,
                exc,
            )
            return JSONResponse(
                status_code=500,
                content={"detail": "Internal server error. Check backend logs for details."},
            )

        duration_ms = (time.perf_counter() - start) * 1000.0
        if response.status_code >= 500:
            logger.error(
                "%s %s -> %s (%.1fms)",
                request.method,
                request.url.path,
                response.status_code,
                duration_ms,
            )
        elif response.status_code >= 400:
            logger.warning(
                "%s %s -> %s (%.1fms)",
                request.method,
                request.url.path,
                response.status_code,
                duration_ms,
            )
        return response

    # 2. Register API v1 Routers
    app.include_router(health_router, prefix=settings.API_V1_PREFIX)
    app.include_router(metrics_router, prefix=settings.API_V1_PREFIX)
    app.include_router(ai_router, prefix=settings.API_V1_PREFIX)
    app.include_router(recovery_router, prefix=settings.API_V1_PREFIX)
    app.include_router(stress_lab_router, prefix=settings.API_V1_PREFIX)
    app.include_router(auth_router, prefix=settings.API_V1_PREFIX)
    app.include_router(devices_router, prefix=settings.API_V1_PREFIX)
    app.include_router(logs_router, prefix=settings.API_V1_PREFIX)

    # 3. Web Dashboard Endpoints
    @app.get("/dashboard", include_in_schema=False)
    def serve_dashboard():
        """Serves the integrated zero-dependency web monitoring dashboard."""
        if STATIC_DASHBOARD_PATH.is_file():
            return FileResponse(STATIC_DASHBOARD_PATH, media_type="text/html")
        return RedirectResponse(url="/docs")

    @app.get("/", include_in_schema=False)
    def root_redirect():
        """Redirects root visitors to the live web dashboard."""
        return RedirectResponse(url="/dashboard")

    return app


app = create_app()

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "backend.app.main:app",
        host=settings.HOST,
        port=settings.PORT,
        reload=settings.DEBUG,
    )
