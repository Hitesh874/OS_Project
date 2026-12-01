"""
AI-OS Doctor - Device Model
Represents registered client workstations running the local OS monitoring agent.
"""

import uuid
import datetime
from sqlalchemy import Column, String, DateTime, ForeignKey
from sqlalchemy.orm import relationship

from backend.app.database.base import Base


class Device(Base):
    __tablename__ = "devices"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    device_name = Column(String(100), nullable=False)
    hostname = Column(String(100), nullable=False)
    os_type = Column(String(50), nullable=False)
    os_version = Column(String(100), nullable=False)
    architecture = Column(String(50), nullable=True)
    processor = Column(String(150), nullable=True)
    api_key_hash = Column(String(255), nullable=True)
    status = Column(String(20), default="online", index=True)
    last_seen_at = Column(DateTime, default=lambda: datetime.datetime.now(datetime.timezone.utc))
    registered_at = Column(DateTime, default=lambda: datetime.datetime.now(datetime.timezone.utc))

    # Relationships
    owner = relationship("User", back_populates="devices")
    metrics = relationship("SystemMetric", back_populates="device", cascade="all, delete-orphan")
    alerts = relationship("Alert", back_populates="device", cascade="all, delete-orphan")
    predictions = relationship("AIPrediction", back_populates="device", cascade="all, delete-orphan")
    recommendations = relationship("Recommendation", back_populates="device", cascade="all, delete-orphan")

    def __repr__(self):
        return f"<Device(id='{self.id}', hostname='{self.hostname}', os='{self.os_type}', status='{self.status}')>"

