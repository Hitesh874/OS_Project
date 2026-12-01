"""
AI-OS Doctor - Phase 4 Database & Persistence Test Suite
Verifies SQLAlchemy ORM models, relational integrity, cascade deletions, and time-series queries.
"""

import datetime
import os
import sys
import unittest
from pathlib import Path

# Add project root to sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from sqlalchemy import create_engine, select, func
from sqlalchemy.orm import sessionmaker

from backend.app.database.base import Base
from backend.app.models import (
    User,
    Device,
    SystemMetric,
    ProcessSnapshot,
    Alert,
    AIPrediction,
    Recommendation,
    RecoveryLog,
)


class TestDatabasePersistence(unittest.TestCase):
    """Verifies relational database tables, relationships, and queries."""

    @classmethod
    def setUpClass(cls):
        # Create an in-memory SQLite database for isolated test execution
        cls.engine = create_engine("sqlite:///:memory:", echo=False)
        cls.SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=cls.engine)
        Base.metadata.create_all(bind=cls.engine)

    def setUp(self):
        self.db = self.SessionLocal()

    def tearDown(self):
        self.db.rollback()
        self.db.close()

    def test_schema_tables_registered(self):
        """Verifies that all 8 models are properly registered in metadata."""
        expected_tables = {
            "users",
            "devices",
            "system_metrics",
            "process_snapshots",
            "alerts",
            "ai_predictions",
            "recommendations",
            "recovery_logs",
        }
        registered = set(Base.metadata.tables.keys())
        self.assertTrue(expected_tables.issubset(registered))

    def test_user_device_relationship(self):
        """Tests user creation and device foreign key association."""
        user = User(
            email="test.student@university.edu",
            hashed_password="fake-bcrypt-hash",
            full_name="Test Student",
        )
        self.db.add(user)
        self.db.commit()

        device = Device(
            id="dev-unique-uuid-001",
            user_id=user.id,
            device_name="Lab-Workstation-1",
            hostname="lab-pc-1",
            os_type="Windows",
            os_version="11 Pro",
        )
        self.db.add(device)
        self.db.commit()

        # Query back via relationship
        queried_user = self.db.execute(select(User).where(User.email == user.email)).scalar_one()
        self.assertEqual(len(queried_user.devices), 1)
        self.assertEqual(queried_user.devices[0].device_name, "Lab-Workstation-1")

    def test_metric_and_process_snapshots_cascade(self):
        """Tests that deleting a SystemMetric automatically cascades to its ProcessSnapshots."""
        device = Device(
            id="dev-cascade-test",
            device_name="Cascade Device",
            hostname="test-host",
            os_type="Linux",
            os_version="Ubuntu 22.04",
        )
        self.db.add(device)
        self.db.commit()

        # Insert Metric
        metric = SystemMetric(
            device_id=device.id,
            cpu_percent=45.2,
            ram_percent=68.1,
            ram_used_mb=10800.0,
            ram_total_mb=16000.0,
            disk_percent=55.0,
            process_count=180,
        )
        self.db.add(metric)
        self.db.flush()

        # Insert 2 child process snapshots
        p1 = ProcessSnapshot(metric_id=metric.id, pid=1001, name="python.exe", cpu_percent=12.5, memory_percent=3.1)
        p2 = ProcessSnapshot(metric_id=metric.id, pid=1002, name="chrome.exe", cpu_percent=8.0, memory_percent=4.5)
        self.db.add_all([p1, p2])
        self.db.commit()

        # Verify insertion
        count_procs = self.db.execute(
            select(func.count(ProcessSnapshot.id)).where(ProcessSnapshot.metric_id == metric.id)
        ).scalar()
        self.assertEqual(count_procs, 2)

        # Delete parent SystemMetric
        self.db.delete(metric)
        self.db.commit()

        # Verify child snapshots were deleted by cascade
        count_after = self.db.execute(
            select(func.count(ProcessSnapshot.id)).where(ProcessSnapshot.metric_id == metric.id)
        ).scalar()
        self.assertEqual(count_after, 0)

    def test_time_series_chronological_query(self):
        """Tests inserting multiple metrics over time and querying chronological window."""
        device_id = "dev-timeseries-001"
        device = Device(
            id=device_id,
            device_name="TS Device",
            hostname="timeseries-host",
            os_type="Windows",
            os_version="11",
        )
        self.db.add(device)
        self.db.commit()

        now = datetime.datetime.now(datetime.timezone.utc)
        # Insert 5 points with increasing timestamps
        for i in range(5):
            m = SystemMetric(
                device_id=device_id,
                timestamp=now + datetime.timedelta(seconds=i * 5),
                cpu_percent=20.0 + i * 5,
                ram_percent=50.0 + i,
                ram_used_mb=8000.0,
                ram_total_mb=16000.0,
                disk_percent=40.0,
                process_count=150,
            )
            self.db.add(m)
        self.db.commit()

        # Query latest 3 metrics
        results = (
            self.db.execute(
                select(SystemMetric)
                .where(SystemMetric.device_id == device_id)
                .order_by(SystemMetric.timestamp.desc())
                .limit(3)
            )
            .scalars()
            .all()
        )
        self.assertEqual(len(results), 3)
        # Latest should have highest CPU
        self.assertEqual(results[0].cpu_percent, 40.0)

    def test_alert_and_prediction_persistence(self):
        """Tests persisting diagnostic alerts and AI predictions."""
        device_id = "dev-ai-test"
        device = Device(id=device_id, device_name="AI Device", hostname="ai-host", os_type="Linux", os_version="Debian")
        self.db.add(device)
        self.db.commit()

        metric = SystemMetric(
            device_id=device_id,
            cpu_percent=96.5,
            ram_percent=94.2,
            ram_used_mb=15000.0,
            ram_total_mb=16000.0,
            disk_percent=80.0,
            process_count=260,
        )
        self.db.add(metric)
        self.db.flush()

        prediction = AIPrediction(
            device_id=device_id,
            metric_id=metric.id,
            is_anomaly=True,
            anomaly_score=0.88,
            degradation_risk=0.92,
            probable_cause="Memory Pressure",
            confidence=0.89,
            contributing_factors='["High RAM utilization (94.2%)", "Elevated page faults"]',
        )
        self.db.add(prediction)
        self.db.flush()

        recommendation = Recommendation(
            prediction_id=prediction.id,
            device_id=device_id,
            category="MEMORY",
            title="Trim Non-Critical Background Working Sets",
            action_steps="Identify memory-heavy processes and evaluate background allocations.",
            impact_level="HIGH",
        )
        self.db.add(recommendation)

        alert = Alert(
            device_id=device_id,
            severity="CRITICAL",
            category="MEMORY",
            title="Severe Memory Pressure Anomaly",
            message="Host RAM crossed 94% threshold.",
        )
        self.db.add(alert)
        self.db.commit()

        # Query back
        pred_saved = self.db.execute(select(AIPrediction).where(AIPrediction.metric_id == metric.id)).scalar_one()
        self.assertTrue(pred_saved.is_anomaly)
        self.assertEqual(pred_saved.probable_cause, "Memory Pressure")
        self.assertEqual(len(pred_saved.recommendations), 1)
        self.assertEqual(pred_saved.recommendations[0].category, "MEMORY")


if __name__ == "__main__":
    unittest.main()

