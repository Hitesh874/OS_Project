"""
AI-OS Doctor - Backend Structured Logging & Error Ring Buffer
Provides centralized Python logging configuration with console output,
thread-safe in-memory log buffering for diagnostics, and optional file logging.
"""

import logging
import threading
import datetime
from collections import deque
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import Any, Deque, Dict, List, Optional


class InMemoryLogHandler(logging.Handler):
    """Thread-safe ring-buffer logging handler for real-time backend log inspection."""

    def __init__(self, max_entries: int = 500):
        super().__init__()
        self._buffer: Deque[Dict[str, Any]] = deque(maxlen=max_entries)
        self._lock = threading.Lock()

    def emit(self, record: logging.LogRecord) -> None:
        try:
            ts = datetime.datetime.fromtimestamp(
                record.created, tz=datetime.timezone.utc
            ).isoformat()
            entry: Dict[str, Any] = {
                "timestamp": ts,
                "level": record.levelname,
                "logger": record.name,
                "message": record.getMessage(),
                "module": record.module,
                "line": record.lineno,
            }
            if record.exc_info:
                entry["traceback"] = self.formatException(record.exc_info)

            with self._lock:
                self._buffer.append(entry)
        except Exception:
            self.handleError(record)

    def get_entries(
        self,
        level: Optional[str] = None,
        limit: int = 100,
    ) -> List[Dict[str, Any]]:
        """Returns most recent log entries, optionally filtered by severity level."""
        with self._lock:
            items = list(self._buffer)

        if level:
            target = level.strip().upper()
            items = [item for item in items if item["level"] == target]

        return list(reversed(items[-limit:]))

    def summary(self) -> Dict[str, int]:
        """Returns counts of buffered entries by severity level."""
        with self._lock:
            items = list(self._buffer)

        return {
            "total": len(items),
            "error_count": sum(1 for i in items if i["level"] in ("ERROR", "CRITICAL")),
            "warning_count": sum(1 for i in items if i["level"] == "WARNING"),
            "info_count": sum(1 for i in items if i["level"] == "INFO"),
        }

    def clear(self) -> int:
        """Clears all buffered log entries and returns the number cleared."""
        with self._lock:
            count = len(self._buffer)
            self._buffer.clear()
            return count


_memory_handler = InMemoryLogHandler(max_entries=500)
_configured = False
_config_lock = threading.Lock()


def setup_logging(log_level: str = "INFO", log_file: Optional[Path] = None) -> logging.Logger:
    """Configures backend application logging once and returns the root application logger."""
    global _configured
    logger = logging.getLogger("aios_doctor")

    with _config_lock:
        if _configured:
            return logger

        numeric_level = getattr(logging, log_level.upper(), logging.INFO)
        logger.setLevel(numeric_level)
        logger.propagate = False

        formatter = logging.Formatter(
            fmt="%(asctime)s | %(levelname)-8s | %(name)s:%(lineno)d | %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )

        # 1. Stream handler (stdout)
        stream_handler = logging.StreamHandler()
        stream_handler.setLevel(numeric_level)
        stream_handler.setFormatter(formatter)
        logger.addHandler(stream_handler)

        # 2. In-memory diagnostic ring buffer
        _memory_handler.setLevel(logging.INFO)
        _memory_handler.setFormatter(formatter)
        logger.addHandler(_memory_handler)

        # 3. Optional rotating file log (best-effort)
        target_log_file = log_file or (
            Path(__file__).resolve().parent.parent.parent.parent / "logs" / "backend.log"
        )
        try:
            target_log_file.parent.mkdir(parents=True, exist_ok=True)
            file_handler = RotatingFileHandler(
                target_log_file,
                maxBytes=2 * 1024 * 1024,
                backupCount=3,
                encoding="utf-8",
            )
            file_handler.setLevel(numeric_level)
            file_handler.setFormatter(formatter)
            logger.addHandler(file_handler)
        except Exception as exc:
            logger.warning("File logging disabled (%s): %s", target_log_file, exc)

        _configured = True
        return logger


def get_logger(name: str = "aios_doctor") -> logging.Logger:
    """Returns a child logger under the configured AI-OS Doctor namespace."""
    setup_logging()
    if name == "aios_doctor" or name.startswith("aios_doctor."):
        return logging.getLogger(name)
    return logging.getLogger(f"aios_doctor.{name}")


def get_memory_log_handler() -> InMemoryLogHandler:
    """Returns the singleton in-memory log handler."""
    setup_logging()
    return _memory_handler
