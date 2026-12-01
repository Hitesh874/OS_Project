"""Pydantic schemas for telemetry ingestion and query endpoints.
These models mirror the JSON payload the OS agent sends and the structures returned by GET routes.
"""
from __future__ import annotations

import datetime
from typing import List, Optional

from pydantic import BaseModel, Field, field_validator


class CPUMetricsSchema(BaseModel):
    cpu_percent: float = Field(..., ge=0.0, le=100.0)
    cpu_freq_mhz: Optional[float] = None
    ctx_switches_per_sec: Optional[float] = 0.0
    interrupts_per_sec: Optional[float] = 0.0
    # For future extensions – per‑core percentages (list of floats 0‑100)
    cpu_percent_per_core: List[float] = Field(default_factory=list)
    physical_cores: Optional[int] = None
    logical_cores: Optional[int] = None


class MemoryMetricsSchema(BaseModel):
    ram_percent: float = Field(..., ge=0.0, le=100.0)
    ram_used_mb: float = Field(..., ge=0.0)
    ram_total_mb: float = Field(..., ge=0.0)
    swap_percent: Optional[float] = 0.0
    swap_used_mb: Optional[float] = 0.0
    swap_total_mb: Optional[float] = 0.0
    page_faults_per_sec: Optional[float] = 0.0


class DiskMetricsSchema(BaseModel):
    disk_percent: float = Field(..., ge=0.0, le=100.0)
    disk_read_mbs: float = Field(default=0.0, ge=0.0)
    disk_write_mbs: float = Field(default=0.0, ge=0.0)
    disk_read_iops: Optional[float] = 0.0
    disk_write_iops: Optional[float] = 0.0
    disk_path: Optional[str] = None
    disk_total_gb: Optional[float] = None
    disk_used_gb: Optional[float] = None
    disk_free_gb: Optional[float] = None


class NetworkMetricsSchema(BaseModel):
    net_sent_kbs: float = Field(default=0.0, ge=0.0)
    net_recv_kbs: float = Field(default=0.0, ge=0.0)
    packets_sent_per_sec: Optional[float] = 0.0
    packets_recv_per_sec: Optional[float] = 0.0
    tcp_connections_count: Optional[int] = 0


class ProcessItemSchema(BaseModel):
    pid: int
    name: str
    cpu_percent: float = Field(..., ge=0.0)
    memory_percent: float = Field(..., ge=0.0, le=100.0)
    num_threads: int = Field(default=1, ge=0)
    status: str = Field(default="running")


class ProcessMetricsSchema(BaseModel):
    process_count: int = Field(..., ge=0)
    running_count: Optional[int] = 0
    top_processes: List[ProcessItemSchema] = Field(default_factory=list)


class DeviceMetadataSchema(BaseModel):
    device_id: str
    hostname: str
    os_type: str
    os_version: str
    architecture: Optional[str] = None
    processor: Optional[str] = None


class TelemetryIngestRequest(BaseModel):
    """Full telemetry payload sent by the agent.
    The field names match those used in ``backend/app/routes/metrics.py``.
    """

    timestamp: str  # ISO‑8601 string – will be parsed server‑side
    device_id: str
    cpu: CPUMetricsSchema
    memory: MemoryMetricsSchema
    disk: DiskMetricsSchema
    network: NetworkMetricsSchema
    process: ProcessMetricsSchema
    device_metadata: Optional[DeviceMetadataSchema] = None

    @field_validator("timestamp")
    @classmethod
    def _valid_ts(cls, v: str) -> str:
        # Simple validation – ensure it can be parsed by datetime.fromisoformat
        try:
            check_val = v[:-1] + "+00:00" if v.endswith("Z") else v
            datetime.datetime.fromisoformat(check_val)
        except Exception as exc:
            raise ValueError(f"Invalid ISO‑8601 timestamp: {exc}")
        return v


class TelemetryIngestResponse(BaseModel):
    status: str = Field(..., description="Result status – e.g., 'success' or 'error'")
    device_id: str
    received_at: str = Field(..., description="Server timestamp when ingest completed (ISO‑8601)")
    message: Optional[str] = None

"""Optional: Summary response for GET latest metrics – re‑uses TelemetryIngestRequest
We expose the same model as response for ``GET /metrics/{device_id}/latest``.
"""
