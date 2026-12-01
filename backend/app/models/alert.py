"""
AI-OS Doctor - Alert Notification Model
Persists threshold violations and critical anomaly notifications.
"""

import datetime
from sqlalchemy import Column, Integer, String, Text, Boolean, DateTime, ForeignKey
from sqlalchemy.orm import relationship

from backend.app.database.base import Base


class Alert(Base):
    __tablename__ = "alerts"

    id = Column(Integer, primary_key=True, autoincrement=True)
    device_id = Column(String(36), ForeignKey("devices.id", ondelete="CASCADE"), nullable=False, index=True)
    timestamp = Column(DateTime, default=lambda: datetime.datetime.now(datetime.timezone.utc), nullable=False)
    severity = Column(String(20), default="WARNING", index=True)  # INFO, WARNING, CRITICAL
    category = Column(String(50), nullable=False)                  # CPU, MEMORY, DISK, ANOMALY
    title = Column(String(150), nullable=False)
    message = Column(Text, nullable=False)
    is_acknowledged = Column(Boolean, default=False, index=True)

    # Relationship
    device = relationship("Device", back_populates="alerts")

    def __repr__(self):
        return f"<Alert(id={self.id}, severity='{self.severity}', title='{self.title}')>"

