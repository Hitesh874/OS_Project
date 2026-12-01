"""
AI-OS Doctor - Health Check Schema
"""

from pydantic import BaseModel, Field


class HealthCheckResponse(BaseModel):
    status: str = Field("healthy", description="Operational state")
    app_name: str
    environment: str
    timestamp: str
    version: str = "1.0.0"

