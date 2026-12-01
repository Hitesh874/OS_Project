"""
AI-OS Doctor - Local SQLite Telemetry Buffer
Provides offline fault tolerance by spooling telemetry snapshots when the backend is unreachable.
Explicitly closes connections to guarantee cross-platform file system unlock (crucial for Windows).
"""

import json
import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path
from typing import List, Tuple, Dict, Any


class OfflineBuffer:
    """Encapsulates a thread-safe local ring-buffer for offline telemetry persistence."""

    def __init__(self, db_path: Path, max_records: int = 5000):
        self.db_path = str(db_path)
        self.max_records = max_records
        self._init_db()

    @contextmanager
    def _get_connection(self):
        """Yields an SQLite connection and guarantees explicit closure on exit."""
        conn = sqlite3.connect(self.db_path, timeout=5.0)
        try:
            conn.execute("PRAGMA journal_mode = WAL;")
            yield conn
        finally:
            conn.close()

    def _init_db(self):
        """Creates the spooling table if not already present."""
        with self._get_connection() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS telemetry_spool (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    created_at REAL NOT NULL,
                    payload TEXT NOT NULL
                );
                """
            )
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_spool_created ON telemetry_spool(created_at);"
            )
            conn.commit()

    def push(self, payload: Dict[str, Any]) -> bool:
        """
        Saves a telemetry dictionary to the local buffer.
        Enforces maximum capacity by purging oldest records if necessary.
        """
        try:
            payload_str = json.dumps(payload)
            now = time.time()
            with self._get_connection() as conn:
                conn.execute(
                    "INSERT INTO telemetry_spool (created_at, payload) VALUES (?, ?);",
                    (now, payload_str),
                )
                # Enforce ring buffer size limit
                conn.execute(
                    """
                    DELETE FROM telemetry_spool
                    WHERE id IN (
                        SELECT id FROM telemetry_spool
                        ORDER BY created_at ASC
                        LIMIT MAX(0, (SELECT COUNT(*) FROM telemetry_spool) - ?)
                    );
                    """,
                    (self.max_records,),
                )
                conn.commit()
            return True
        except Exception:
            return False

    def peek(self, limit: int = 25) -> List[Tuple[int, Dict[str, Any]]]:
        """
        Retrieves up to `limit` oldest queued telemetry payloads for replay.
        """
        items: List[Tuple[int, Dict[str, Any]]] = []
        try:
            with self._get_connection() as conn:
                cursor = conn.execute(
                    "SELECT id, payload FROM telemetry_spool ORDER BY created_at ASC LIMIT ?;",
                    (limit,),
                )
                for row_id, payload_str in cursor.fetchall():
                    try:
                        items.append((row_id, json.loads(payload_str)))
                    except Exception:
                        continue
        except Exception:
            pass
        return items

    def remove(self, ids: List[int]) -> int:
        """Deletes acknowledged telemetry records after successful transmission."""
        if not ids:
            return 0
        try:
            placeholders = ",".join("?" for _ in ids)
            with self._get_connection() as conn:
                cursor = conn.execute(
                    f"DELETE FROM telemetry_spool WHERE id IN ({placeholders});",
                    ids,
                )
                conn.commit()
                return cursor.rowcount
        except Exception:
            return 0

    def count(self) -> int:
        """Returns the number of queued telemetry records awaiting transmission."""
        try:
            with self._get_connection() as conn:
                cursor = conn.execute("SELECT COUNT(*) FROM telemetry_spool;")
                res = cursor.fetchone()
                return int(res[0]) if res else 0
        except Exception:
            return 0
