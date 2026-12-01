"""
AI-OS Doctor - API Routes Package
"""

from .health import router as health_router
from .metrics import router as metrics_router
from .ai import router as ai_router
from .recovery import router as recovery_router
from .stress_lab import router as stress_lab_router
from .auth import router as auth_router
from .devices import router as devices_router
from .logs import router as logs_router

__all__ = [
    "health_router",
    "metrics_router",
    "ai_router",
    "recovery_router",
    "stress_lab_router",
    "auth_router",
    "devices_router",
    "logs_router",
]
