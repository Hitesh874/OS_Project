"""
AI-OS Doctor - AI Recommendation Engine Test Suite
Verifies rule-based remediation playbooks, non-destructive safety guarantees,
database persistence, and recovery REST API endpoints.
"""

import sys
import unittest
from pathlib import Path

# Add project root to sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from fastapi.testclient import TestClient
from backend.app.main import app
from backend.app.database.session import init_db, SessionLocal
from backend.app.core.config import settings
from backend.app.models import Device, AIPrediction, SystemMetric, Recommendation
from backend.app.services.rca_service import RCADiagnosis
from backend.app.services.recommendation_service import RecommendationEngine, RemediationPlan
from agent.agent import OSMonitoringAgent
from agent.config import AgentConfig


class TestRecommendationService(unittest.TestCase):
    """Test suite for AI Recommendation Engine and Recovery API endpoints."""

    @classmethod
    def setUpClass(cls):
        init_db()
        cls.client = TestClient(app)
        cls.valid_key = settings.AGENT_INGESTION_KEY
        cls.test_device_id = "test-rec-device-9999"

        # Ensure test device exists in DB
        with SessionLocal() as db:
            dev = db.query(Device).filter(Device.id == cls.test_device_id).first()
            if not dev:
                dev = Device(
                    id=cls.test_device_id,
                    device_name="Test-Rec-Node",
                    hostname="rec-host",
                    os_type="Windows",
                    os_version="11",
                )
                db.add(dev)
                db.commit()

    def test_generate_recommendations_for_memory_pressure(self):
        """Verifies Memory Pressure generates non-destructive working set trimming playbook."""
        mem_diagnosis = RCADiagnosis(
            probable_cause="Memory Pressure & Thrashing",
            category="MEMORY",
            confidence=0.88,
            is_anomaly=True,
            dominant_metric="ram_percent",
            max_z_score=4.2,
            subsystem_scores={"MEMORY": 5.4, "CPU": 0.5, "DISK": 0.2, "PROCESS": 0.1, "NETWORK": 0.1},
            contributing_factors=[],
            suspect_processes=[{"pid": 4120, "name": "mem_hog.exe", "memory_percent": 24.5}],
            clinical_summary="RAM usage is severely elevated.",
            recommended_action_hints=[],
        )

        plans = RecommendationEngine.generate_recommendations(mem_diagnosis, degradation_risk=0.85)
        self.assertGreaterEqual(len(plans), 1)

        primary = plans[0]
        self.assertEqual(primary.category, "MEMORY")
        self.assertEqual(primary.impact_level, "HIGH")
        self.assertEqual(primary.safe_action_type, "TRIM_MEMORY_WORKING_SETS")
        self.assertIn("mem_hog.exe", primary.culprit_context)
        self.assertIn("Non-destructive", primary.safety_rationale)
        self.assertGreaterEqual(len(primary.action_steps), 3)

    def test_generate_recommendations_for_cpu_saturation(self):
        """Verifies CPU Saturation generates thread priority de-escalation playbook."""
        cpu_diagnosis = RCADiagnosis(
            probable_cause="CPU Compute Saturation",
            category="CPU",
            confidence=0.92,
            is_anomaly=True,
            dominant_metric="cpu_percent",
            max_z_score=5.1,
            subsystem_scores={"CPU": 6.2, "MEMORY": 0.4, "DISK": 0.1, "PROCESS": 0.2, "NETWORK": 0.1},
            contributing_factors=[],
            suspect_processes=[{"pid": 8812, "name": "compute_worker.exe", "cpu_percent": 75.0}],
            clinical_summary="CPU scheduler is saturated.",
            recommended_action_hints=[],
        )

        plans = RecommendationEngine.generate_recommendations(cpu_diagnosis, degradation_risk=0.90)
        self.assertGreaterEqual(len(plans), 1)

        primary = plans[0]
        self.assertEqual(primary.category, "CPU")
        self.assertEqual(primary.impact_level, "HIGH")
        self.assertEqual(primary.safe_action_type, "THROTTLE_THREAD_PRIORITY")
        self.assertIn("compute_worker.exe", primary.culprit_context)
        self.assertIn("Non-destructive", primary.safety_rationale)

    def test_generate_recommendations_for_disk_bottleneck(self):
        """Verifies Disk I/O Bottleneck generates buffered I/O flush playbook."""
        disk_diagnosis = RCADiagnosis(
            probable_cause="Disk I/O Bottleneck",
            category="DISK",
            confidence=0.84,
            is_anomaly=True,
            dominant_metric="disk_write_mbs",
            max_z_score=6.3,
            subsystem_scores={"DISK": 7.0, "CPU": 0.5, "MEMORY": 0.3, "PROCESS": 0.1, "NETWORK": 0.1},
            contributing_factors=[],
            suspect_processes=[],
            clinical_summary="Secondary storage queues are saturated.",
            recommended_action_hints=[],
        )

        plans = RecommendationEngine.generate_recommendations(disk_diagnosis, degradation_risk=0.72)
        primary = plans[0]
        self.assertEqual(primary.category, "DISK")
        self.assertEqual(primary.safe_action_type, "DEFER_DISK_FLUSH_BUFFERS")
        self.assertIn("Preserves data integrity", primary.safety_rationale)

    def test_generate_recommendations_for_process_burst(self):
        """Verifies Process Burst generates orphaned worker pruning playbook."""
        proc_diagnosis = RCADiagnosis(
            probable_cause="Process Proliferation & Thrashing",
            category="PROCESS",
            confidence=0.80,
            is_anomaly=True,
            dominant_metric="process_count",
            max_z_score=3.8,
            subsystem_scores={"PROCESS": 4.5, "CPU": 0.4, "MEMORY": 0.2, "DISK": 0.1, "NETWORK": 0.1},
            contributing_factors=[],
            suspect_processes=[],
            clinical_summary="Process count surge.",
            recommended_action_hints=[],
        )

        plans = RecommendationEngine.generate_recommendations(proc_diagnosis, degradation_risk=0.60)
        primary = plans[0]
        self.assertEqual(primary.category, "PROCESS")
        self.assertEqual(primary.safe_action_type, "CLEAN_ORPHANED_WORKERS")

    def test_generate_recommendations_for_normal_state(self):
        """Verifies Normal state outputs zero-intervention observability guidance."""
        normal_diagnosis = RCADiagnosis(
            probable_cause="Normal Operating Parameters",
            category="NORMAL",
            confidence=0.96,
            is_anomaly=False,
            dominant_metric="none",
            max_z_score=0.4,
            subsystem_scores={"NORMAL": 0.0},
            contributing_factors=[],
            suspect_processes=[],
            clinical_summary="Nominal performance.",
            recommended_action_hints=[],
        )

        plans = RecommendationEngine.generate_recommendations(normal_diagnosis, degradation_risk=0.05)
        primary = plans[0]
        self.assertEqual(primary.category, "NORMAL")
        self.assertEqual(primary.impact_level, "LOW")
        self.assertEqual(primary.safe_action_type, "MAINTAIN_OBSERVABILITY")

    def test_database_persistence_and_retrieval(self):
        """Verifies persisting recommendations to database and querying by device_id."""
        plan = RemediationPlan(
            category="MEMORY",
            title="Unit Test Recommendation Plan",
            impact_level="HIGH",
            priority=1,
            safe_action_type="TRIM_MEMORY_WORKING_SETS",
            estimated_recovery_delta="+20 Pts",
            action_steps=["Step 1: Check memory", "Step 2: Flush caches"],
            safety_rationale="Fully safe test rationale",
        )

        with SessionLocal() as db:
            persisted = RecommendationEngine.persist_recommendations(
                db=db,
                plans=[plan],
                device_id=self.test_device_id,
                prediction_id=None,
            )
            self.assertEqual(len(persisted), 1)
            rec_id = persisted[0].id

            # Retrieve via helper
            records = RecommendationEngine.get_device_recommendations(db, self.test_device_id, limit=5)
            self.assertGreaterEqual(len(records), 1)
            match = next((r for r in records if r["id"] == rec_id), None)
            self.assertIsNotNone(match)
            self.assertEqual(match["category"], "MEMORY")
            self.assertEqual(match["title"], "Unit Test Recommendation Plan")
            self.assertEqual(len(match["action_steps"]), 2)

    def test_recovery_api_endpoints(self):
        """Verifies GET /api/v1/recovery/{device_id}/recommendations returns 200 OK and valid JSON."""
        # Ingest telemetry for the test device to generate live diagnosis and recommendations
        agent = OSMonitoringAgent(AgentConfig())
        live_payload = agent.sample_all()
        live_payload["device_id"] = self.test_device_id

        headers = {"X-Device-Key": self.valid_key}
        ingest_res = self.client.post("/api/v1/metrics/ingest", json=live_payload, headers=headers)
        self.assertEqual(ingest_res.status_code, 201)

        # Trigger diagnostics to run recommendation engine
        diag_res = self.client.get(f"/api/v1/ai/{self.test_device_id}/diagnostics")
        self.assertEqual(diag_res.status_code, 200)
        diag = diag_res.json()
        self.assertIn("recommendations", diag)
        self.assertIsInstance(diag["recommendations"], list)
        self.assertGreaterEqual(len(diag["recommendations"]), 1)

        # Call recovery recommendations endpoint
        rec_res = self.client.get(f"/api/v1/recovery/{self.test_device_id}/recommendations")
        self.assertEqual(rec_res.status_code, 200)
        rec_data = rec_res.json()
        self.assertEqual(rec_data["status"], "success")
        self.assertEqual(rec_data["device_id"], self.test_device_id)
        self.assertGreaterEqual(rec_data["count"], 1)

        # Call single recommendation endpoint
        first_rec_id = rec_data["recommendations"][0]["id"]
        detail_res = self.client.get(f"/api/v1/recovery/{self.test_device_id}/recommendations/{first_rec_id}")
        self.assertEqual(detail_res.status_code, 200)
        detail_data = detail_res.json()
        self.assertEqual(detail_data["status"], "success")
        self.assertEqual(detail_data["data"]["id"], first_rec_id)


if __name__ == "__main__":
    unittest.main()

