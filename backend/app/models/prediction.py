"""
AI-OS Doctor - AI Prediction Model
Stores anomaly detection flags, degradation forecasts, and root-cause attributions.
"""

import datetime
from sqlalchemy import Column, Integer, Float, Boolean, String, Text, DateTime, ForeignKey
from sqlalchemy.orm import relationship

from backend.app.database.base import Base


class AIPrediction(Base):
    __tablename__ = "ai_predictions"

    id = Column(Integer, primary_key=True, autoincrement=True)
    device_id = Column(String(36), ForeignKey("devices.id", ondelete="CASCADE"), nullable=False, index=True)
    metric_id = Column(Integer, ForeignKey("system_metrics.id", ondelete="CASCADE"), nullable=False, unique=True)
    timestamp = Column(DateTime, default=lambda: datetime.datetime.now(datetime.timezone.utc), nullable=False)

    is_anomaly = Column(Boolean, nullable=False, default=False)
    anomaly_score = Column(Float, nullable=False, default=0.0)
    degradation_risk = Column(Float, nullable=False, default=0.0)
    probable_cause = Column(String(100), nullable=True)
    confidence = Column(Float, nullable=True)
    contributing_factors = Column(Text, nullable=True)  # JSON-encoded array of feature deviations

    # Relationships
    device = relationship("Device", back_populates="predictions")
    metric = relationship("SystemMetric", back_populates="prediction")
    recommendations = relationship("Recommendation", back_populates="prediction", cascade="all, delete-orphan")

    def __repr__(self):
        return f"<AIPrediction(id={self.id}, is_anomaly={self.is_anomaly}, score={self.anomaly_score}, cause='{self.probable_cause}')>"

