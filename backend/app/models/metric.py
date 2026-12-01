"""
AI-OS Doctor - Telemetry & Process Models
Stores time-series operating system hardware metrics and top-N workload snapshots.
"""

import datetime
from sqlalchemy import Column, Integer, Float, String, DateTime, ForeignKey, Index
from sqlalchemy.orm import relationship

from backend.app.database.base import Base


class SystemMetric(Base):
    __tablename__ = "system_metrics"

    id = Column(Integer, primary_key=True, autoincrement=True)
    device_id = Column(String(36), ForeignKey("devices.id", ondelete="CASCADE"), nullable=False, index=True)
    timestamp = Column(DateTime, default=lambda: datetime.datetime.now(datetime.timezone.utc), nullable=False, index=True)

    # CPU Telemetry
    cpu_percent = Column(Float, nullable=False)
    cpu_freq_mhz = Column(Float, nullable=True)
    ctx_switches_per_sec = Column(Float, default=0.0)

    # Memory Telemetry
    ram_percent = Column(Float, nullable=False)
    ram_used_mb = Column(Float, nullable=False)
    ram_total_mb = Column(Float, nullable=False)
    swap_percent = Column(Float, default=0.0)
    page_faults_per_sec = Column(Float, default=0.0)

    # Disk Telemetry
    disk_percent = Column(Float, nullable=False)
    disk_read_mbs = Column(Float, default=0.0)
    disk_write_mbs = Column(Float, default=0.0)

    # Network Telemetry
    net_sent_kbs = Column(Float, default=0.0)
    net_recv_kbs = Column(Float, default=0.0)

    # Global Process Metrics
    process_count = Column(Integer, nullable=False)

    # Composite Index for fast time-series slice queries
    __table_args__ = (
        Index("idx_metric_device_time", "device_id", "timestamp"),
    )

    # Relationships
    device = relationship("Device", back_populates="metrics")
    processes = relationship("ProcessSnapshot", back_populates="metric", cascade="all, delete-orphan")
    prediction = relationship("AIPrediction", back_populates="metric", uselist=False, cascade="all, delete-orphan")

    def __repr__(self):
        return f"<SystemMetric(id={self.id}, device='{self.device_id}', cpu={self.cpu_percent}%, ram={self.ram_percent}%)>"


class ProcessSnapshot(Base):
    __tablename__ = "process_snapshots"

    id = Column(Integer, primary_key=True, autoincrement=True)
    metric_id = Column(Integer, ForeignKey("system_metrics.id", ondelete="CASCADE"), nullable=False, index=True)
    pid = Column(Integer, nullable=False)
    name = Column(String(150), nullable=False)
    cpu_percent = Column(Float, nullable=False)
    memory_percent = Column(Float, nullable=False)
    num_threads = Column(Integer, default=1)
    status = Column(String(30), default="running")

    # Relationship
    metric = relationship("SystemMetric", back_populates="processes")

    def __repr__(self):
        return f"<ProcessSnapshot(pid={self.pid}, name='{self.name}', cpu={self.cpu_percent}%, mem={self.memory_percent}%)>"

