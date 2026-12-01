"""
AI-OS Doctor - Schemas Package
"""

from .metric import (
    CPUMetricsSchema,
    MemoryMetricsSchema,
    DiskMetricsSchema,
    ProcessItemSchema,
    ProcessMetricsSchema,
    NetworkMetricsSchema,
    DeviceMetadataSchema,
    TelemetryIngestRequest,
    TelemetryIngestResponse,
)
from .health import HealthCheckResponse
from .recovery import (
    RecoverySimulateRequest,
    RecoveryExecuteRequest,
    RecoverySimulationResponse,
    RecoveryHistoryItem,
)
from .stress import StressTriggerRequest, StressStatusResponse
from .auth import (
    UserRegisterRequest,
    UserLoginRequest,
    TokenResponse,
    UserProfileResponse,
)
from .device import (
    DeviceEnrollRequest,
    DeviceEnrollResponse,
    DeviceSummaryItem,
)

__all__ = [
    "CPUMetricsSchema",
    "MemoryMetricsSchema",
    "DiskMetricsSchema",
    "ProcessItemSchema",
    "ProcessMetricsSchema",
    "NetworkMetricsSchema",
    "DeviceMetadataSchema",
    "TelemetryIngestRequest",
    "TelemetryIngestResponse",
    "HealthCheckResponse",
    "RecoverySimulateRequest",
    "RecoveryExecuteRequest",
    "RecoverySimulationResponse",
    "RecoveryHistoryItem",
    "StressTriggerRequest",
    "StressStatusResponse",
    "UserRegisterRequest",
    "UserLoginRequest",
    "TokenResponse",
    "UserProfileResponse",
    "DeviceEnrollRequest",
    "DeviceEnrollResponse",
    "DeviceSummaryItem",
]

