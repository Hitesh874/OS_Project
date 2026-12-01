"""
AI-OS Doctor - Recommendations & Recovery Simulation Models
Tracks AI-generated remediation guidance and simulation execution histories.
"""

import datetime
from sqlalchemy import Column, Integer, Float, Boolean, String, Text, DateTime, ForeignKey
from sqlalchemy.orm import relationship

from backend.app.database.base import Base


class Recommendation(Base):
    __tablename__ = "recommendations"

    id = Column(Integer, primary_key=True, autoincrement=True)
    prediction_id = Column(Integer, ForeignKey("ai_predictions.id", ondelete="SET NULL"), nullable=True)
    device_id = Column(String(36), ForeignKey("devices.id", ondelete="CASCADE"), nullable=False, index=True)
    timestamp = Column(DateTime, default=lambda: datetime.datetime.now(datetime.timezone.utc), nullable=False)
    category = Column(String(50), nullable=False)  # MEMORY, CPU, DISK, PROCESS
    title = Column(String(150), nullable=False)
    action_steps = Column(Text, nullable=False)
    impact_level = Column(String(20), default="MEDIUM")  # LOW, MEDIUM, HIGH

    # Relationships
    prediction = relationship("AIPrediction", back_populates="recommendations")
    device = relationship("Device", back_populates="recommendations")
    recovery_logs = relationship("RecoveryLog", back_populates="recommendation")

    def __repr__(self):
        return f"<Recommendation(id={self.id}, title='{self.title}', impact='{self.impact_level}')>"


class RecoveryLog(Base):
    __tablename__ = "recovery_logs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    recommendation_id = Column(Integer, ForeignKey("recommendations.id", ondelete="SET NULL"), nullable=True)
    device_id = Column(String(36), ForeignKey("devices.id", ondelete="CASCADE"), nullable=False, index=True)
    executed_at = Column(DateTime, default=lambda: datetime.datetime.now(datetime.timezone.utc), nullable=False)
    action_name = Column(String(100), nullable=False)
    is_simulated = Column(Boolean, default=True)
    metrics_before = Column(Text, nullable=False)  # JSON-encoded pre-remediation metrics
    metrics_after = Column(Text, nullable=False)   # JSON-encoded post-remediation metrics
    recovery_score_delta = Column(Float, default=0.0)

    # Relationship
    recommendation = relationship("Recommendation", back_populates="recovery_logs")

    def __repr__(self):
        return f"<RecoveryLog(id={self.id}, action='{self.action_name}', simulated={self.is_simulated}, delta={self.recovery_score_delta})>"

