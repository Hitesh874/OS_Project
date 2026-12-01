"""
AI-OS Doctor - Recovery & Simulation Pydantic Schemas
Validates payloads for safe remediation simulations and human-confirmed actions.
"""

from typing import Optional, Dict, Any, List
from pydantic import BaseModel, Field


class RecoverySimulateRequest(BaseModel):
    """Request payload to simulate remediation on an operating system device."""
    recommendation_id: Optional[int] = Field(default=None, description="Linked recommendation ID")
    action_type: str = Field(default="TRIM_MEMORY_WORKING_SETS", description="Remediation action keyword")


class RecoveryExecuteRequest(BaseModel):
    """Request payload to safely execute non-destructive remediation."""
    action_type: str = Field(..., description="Action to execute")
    target_pid: Optional[int] = Field(default=None, description="Target process PID if applicable")
    user_confirmed: bool = Field(default=False, description="Explicit user confirmation for actions")


class RecoverySimulationResponse(BaseModel):
    """Projected hardware before/after comparison and recovery delta."""
    status: str = "success"
    device_id: str
    simulation: Dict[str, Any]


class RecoveryHistoryItem(BaseModel):
    """Historical recovery log entry."""
    id: int
    recommendation_id: Optional[int]
    device_id: str
    executed_at: str
    action_name: str
    is_simulated: bool
    recovery_score_delta: float
    metrics_before: Dict[str, Any]
    metrics_after: Dict[str, Any]

