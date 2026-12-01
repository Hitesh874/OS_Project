"""
AI-OS Doctor - Agent HTTP Telemetry Client
Dispatches hardware metrics to the FastAPI ingestion gateway with offline buffer synchronization.
"""

from typing import Dict, Any, Tuple
import requests

from .config import AgentConfig
from .buffer import OfflineBuffer


class TelemetryAPIClient:
    """Manages authenticated telemetry transmission and automatic spool replay."""

    def __init__(self, config: AgentConfig, buffer: OfflineBuffer):
        self.config = config
        self.buffer = buffer
        self.session = requests.Session()
        self.session.headers.update({
            "Content-Type": "application/json",
            "X-Device-Key": self.config.api_key,
            "User-Agent": f"AI-OS-Doctor-Agent/{self.config.os_type}",
        })

    def send_telemetry(self, payload: Dict[str, Any]) -> Tuple[bool, str]:
        """
        Attempts to deliver telemetry directly to the backend.
        If network fails, seamlessly saves payload to the local buffer.
        If connection succeeds and buffer contains backlogged rows, flushes backlogged entries.
        """
        # Inject standard host device identity
        payload["device_id"] = self.config.device_id
        payload["device_metadata"] = self.config.get_device_info()

        try:
            resp = self.session.post(
                self.config.ingest_endpoint,
                json=payload,
                timeout=3.5,
            )

            if resp.status_code in (200, 201):
                # Backend reachable: attempt to drain any backlogged records
                self._drain_buffer()
                return True, f"HTTP {resp.status_code} OK"
            else:
                # Backend returned an error response (e.g. 500, 502) -> Spool
                self.buffer.push(payload)
                return False, f"Server rejected payload (HTTP {resp.status_code})"

        except requests.exceptions.RequestException as e:
            # Network link down, DNS resolution failure, or server offline -> Spool
            self.buffer.push(payload)
            buffered_total = self.buffer.count()
            return False, f"Backend offline ({type(e).__name__}); spooled to buffer (Queue size: {buffered_total})"

    def _drain_buffer(self, batch_size: int = 25):
        """Replays backlogged telemetry records once connectivity is re-established."""
        backlog = self.buffer.peek(limit=batch_size)
        if not backlog:
            return

        flushed_ids = []
        for record_id, old_payload in backlog:
            try:
                resp = self.session.post(
                    self.config.ingest_endpoint,
                    json=old_payload,
                    timeout=2.0,
                )
                if resp.status_code in (200, 201):
                    flushed_ids.append(record_id)
                else:
                    break
            except requests.exceptions.RequestException:
                # Intermittent network flap; cease replay until next cycle
                break

        if flushed_ids:
            self.buffer.remove(flushed_ids)

