"""
AI-OS Doctor - Backend Diagnostic Logs Routes
Exposes recent structured application logs, error counts, and log buffer management.
"""

from typing import Optional
from fastapi import APIRouter, Query

from backend.app.core.logging_config import get_memory_log_handler

router = APIRouter(prefix="/logs", tags=["Backend Logs"])


@router.get(
    "",
    summary="Get Recent Backend Application & Error Logs",
)
def get_backend_logs(
    level: Optional[str] = Query(
        default=None,
        description="Optional severity filter (INFO, WARNING, ERROR, CRITICAL)",
    ),
    limit: int = Query(default=100, ge=1, le=500),
):
    """Returns recent structured backend logs and error summary counts from the ring buffer."""
    handler = get_memory_log_handler()
    entries = handler.get_entries(level=level, limit=limit)
    summary = handler.summary()
    return {
        "status": "success",
        "summary": summary,
        "count": len(entries),
        "logs": entries,
    }


@router.delete(
    "",
    summary="Clear Buffered Backend Logs",
)
def clear_backend_logs():
    """Clears the in-memory backend diagnostic log buffer."""
    handler = get_memory_log_handler()
    cleared = handler.clear()
    return {
        "status": "success",
        "cleared": cleared,
    }
