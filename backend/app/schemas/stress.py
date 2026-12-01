"""
AI-OS Doctor - OS Stress Lab Pydantic Validation Schemas
Validates parameters for synthetic hardware stress workloads and real-time status telemetry.
"""

from typing import Optional
from pydantic import BaseModel, Field


class StressTriggerRequest(BaseModel):
    """Payload to trigger a controlled synthetic failure mode in the OS Stress Lab."""
    test_type: str = Field(..., description="Target subsystem stress type: CPU, MEMORY, DISK, or BURST")
    duration_seconds: float = Field(default=10.0, ge=2.0, le=20.0, description="Duration in seconds (enforced cap: 20s)")


class StressStatusResponse(BaseModel):
    """Real-time execution status of synthetic stress workers."""
    is_active: bool
    current_test: Optional[str] = None
    pid: Optional[int] = None
    duration_seconds: float = 0.0
    elapsed_seconds: float = 0.0
    remaining_seconds: float = 0.0
    message: str

