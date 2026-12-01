"""
AI-OS Doctor - Agent Configuration & Device Profile Manager
Loads agent operational parameters from environment variables, .env file, and host OS metadata.
"""

import os
import platform
import socket
import uuid
from pathlib import Path
from typing import Dict, Any


def load_env_file(filepath: Path = Path(".env")) -> Dict[str, str]:
    """Simple parser for key=value .env files without external dependencies."""
    env_vars = {}
    if filepath.is_file():
        try:
            with open(filepath, "r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if line and not line.startswith("#") and "=" in line:
                        k, v = line.split("=", 1)
                        env_vars[k.strip()] = v.strip().strip("\"'")
        except Exception:
            pass
    return env_vars


class AgentConfig:
    """Encapsulates runtime parameters and hardware identity for the OS Monitoring Agent."""

    def __init__(self):
        # 1. Search for .env in current and parent directories
        env_map = {}
        for search_path in [Path(".env"), Path("../.env"), Path(__file__).resolve().parent.parent / ".env"]:
            if search_path.is_file():
                env_map = load_env_file(search_path)
                break

        # 2. Network & Ingestion Settings
        self.backend_url = (
            os.getenv("BACKEND_URL")
            or env_map.get("BACKEND_URL")
            or "http://127.0.0.1:8000"
        ).rstrip("/")
        
        self.ingest_endpoint = f"{self.backend_url}/api/v1/metrics/ingest"
        
        self.api_key = (
            os.getenv("AGENT_INGESTION_KEY")
            or env_map.get("AGENT_INGESTION_KEY")
            or "dev-agent-key-secret-9876543210"
        )

        # 3. Telemetry Timing
        interval_val = os.getenv("TELEMETRY_INTERVAL_SECONDS") or env_map.get("TELEMETRY_INTERVAL_SECONDS", "5.0")
        try:
            self.interval = max(float(interval_val), 1.0)
        except ValueError:
            self.interval = 5.0

        # 4. Local Buffer Resilience
        self.buffer_db_path = Path(
            os.getenv("AGENT_BUFFER_PATH")
            or env_map.get("AGENT_BUFFER_PATH")
            or "agent_buffer.db"
        )
        self.max_buffer_records = int(env_map.get("MAX_OFFLINE_BUFFER_RECORDS", 5000))

        # 5. Persistent Device Identifier
        self.device_id_file = Path("agent_device_id.txt")
        self.device_id = self._get_or_create_device_id()

        # 6. Host Hardware Metadata
        self.hostname = socket.gethostname()
        self.os_type = platform.system()
        self.os_version = f"{platform.release()} ({platform.version()})"
        self.architecture = platform.machine()
        self.processor = platform.processor() or "Unknown"

    def _get_or_create_device_id(self) -> str:
        """Ensures the device retains a stable UUID across restarts."""
        if self.device_id_file.is_file():
            try:
                val = self.device_id_file.read_text(encoding="utf-8").strip()
                if val:
                    return val
            except Exception:
                pass
        
        new_id = str(uuid.uuid4())
        try:
            self.device_id_file.write_text(new_id, encoding="utf-8")
        except Exception:
            pass
        return new_id

    def get_device_info(self) -> Dict[str, Any]:
        """Returns standard host identification headers."""
        return {
            "device_id": self.device_id,
            "hostname": self.hostname,
            "os_type": self.os_type,
            "os_version": self.os_version,
            "architecture": self.architecture,
            "processor": self.processor,
        }

