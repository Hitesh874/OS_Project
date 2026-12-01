"""
AI-OS Doctor - Device Enrollment & Management Pydantic Schemas
Validates hardware workstation registration payloads and API key issuance.
"""

from typing import Optional, List
from pydantic import BaseModel, Field


class DeviceEnrollRequest(BaseModel):
    """Payload to enroll a new client machine under the authenticated user account."""
    device_name: str = Field(..., min_length=2, max_length=100, description="Human-readable device label")
    hostname: str = Field(..., description="System hostname")
    os_type: str = Field(..., description="Operating system family (e.g., Windows, Linux, Darwin)")
    os_version: str = Field(..., description="OS release version")
    architecture: Optional[str] = Field(default="x86_64", description="CPU Architecture")
    processor: Optional[str] = Field(default=None, description="Processor description")


class DeviceEnrollResponse(BaseModel):
    """Enrollment confirmation returning the cryptographically generated device API key."""
    status: str = "success"
    device_id: str
    device_name: str
    api_key: str = Field(..., description="One-time plaintext API key to configure in agent config")
    status_label: str = "enrolled"
    message: str = "Store this API key safely; it cannot be retrieved again."


class DeviceSummaryItem(BaseModel):
    """Device summary descriptor for dashboard device selection."""
    id: str
    device_name: str
    hostname: str
    os_type: str
    os_version: str
    architecture: Optional[str]
    status: str
    registered_at: str
    last_seen_at: str

