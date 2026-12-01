"""
AI-OS Doctor - Safe Self-Recovery & Simulation Engine Test Suite
Verifies recovery physics simulations, before/after trajectory deltas,
hard safety execution guardrails, database audit logging, and REST API endpoints.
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
from backend.app.models import Device, RecoveryLog, SystemMetric
from backend.app.services.recovery_service import SafeRecoveryEngine, RecoverySimulationResult
from backend.app.services.health_service import OSHealthService
from agent.agent import OSMonitoringAgent
from agent.config import AgentConfig


class TestRecoveryService(unittest.TestCase):
    """Test suite for SafeRecoveryEngine and Recovery API endpoints."""

    @classmethod
    def setUpClass(cls):
        init_db()
        cls.client = TestClient(app)
        cls.valid_key = settings.AGENT_INGESTION_KEY
        cls.test_device_id = "test-recovery-dev-7777"
        cls.engine = SafeRecoveryEngine()

        # Ensure device exists
        with SessionLocal() as db:
            dev = db.query(Device).filter(Device.id == cls.test_device_id).first()
            if not dev:
                dev = Device(
                    id=cls.test_device_id,
                    device_name="Test-Recovery-Node",
                    hostname="recovery-host",
                    os_type="Windows",
                    os_version="11",
                )
                db.add(dev)
                db.commit()

    def test_simulation_memory_pressure_recovery(self):
        """Verifies simulated memory trimming calculates correct projected RAM drop and health boost."""
        stressed_metrics = {
            "cpu_percent": 25.0,
            "ram_percent": 94.5,
            "disk_percent": 3.5,
            "disk_write_mbs": 2.0,
            "disk_read_mbs": 1.0,
            "process_count": 328.0,
            "ctx_switches_per_sec": 38000.0,
            "page_faults_per_sec": 24000.0,
            "swap_percent": 12.0,
        }

        res = self.engine.simulate_recovery(
            current_metrics=stressed_metrics,
            action_type="TRIM_MEMORY_WORKING_SETS",
            current_risk=0.85,
        )

        self.assertTrue(res.is_simulated)
        self.assertLess(res.metrics_after["ram_percent"], res.metrics_before["ram_percent"])
        self.assertLess(res.metrics_after["page_faults_per_sec"], res.metrics_before["page_faults_per_sec"])
        self.assertGreater(res.health_after, res.health_before)
        self.assertGreaterEqual(res.health_delta, 10)
        self.assertLess(res.risk_after, res.risk_before)
        self.assertIn("Non-destructive", res.safety_guarantee)

    def test_simulation_cpu_saturation_recovery(self):
        """Verifies simulated CPU priority throttling calculates projected load reduction."""
        stressed_metrics = {
            "cpu_percent": 92.0,
            "ram_percent": 80.0,
            "disk_percent": 3.5,
            "disk_write_mbs": 2.0,
            "disk_read_mbs": 1.0,
            "process_count": 328.0,
            "ctx_switches_per_sec": 85000.0,
            "page_faults_per_sec": 1200.0,
            "swap_percent": 4.0,
        }

        res = self.engine.simulate_recovery(
            current_metrics=stressed_metrics,
            action_type="THROTTLE_THREAD_PRIORITY",
            current_risk=0.90,
        )

        self.assertLess(res.metrics_after["cpu_percent"], res.metrics_before["cpu_percent"])
        self.assertLess(res.metrics_after["ctx_switches_per_sec"], res.metrics_before["ctx_switches_per_sec"])
        self.assertGreater(res.health_after, res.health_before)
        self.assertGreaterEqual(res.health_delta, 15)

    def test_simulation_disk_bottleneck_recovery(self):
        """Verifies simulated disk buffer deferral reduces I/O throughput."""
        stressed_metrics = {
            "cpu_percent": 30.0,
            "ram_percent": 82.0,
            "disk_percent": 15.0,
            "disk_write_mbs": 110.0,
            "disk_read_mbs": 40.0,
            "process_count": 328.0,
            "ctx_switches_per_sec": 40000.0,
            "page_faults_per_sec": 15000.0,
            "swap_percent": 4.0,
        }

        res = self.engine.simulate_recovery(
            current_metrics=stressed_metrics,
            action_type="DEFER_DISK_FLUSH_BUFFERS",
            current_risk=0.75,
        )

        self.assertLess(res.metrics_after["disk_write_mbs"], res.metrics_before["disk_write_mbs"])
        self.assertGreater(res.health_after, res.health_before)

    def test_simulation_process_burst_recovery(self):
        """Verifies simulated process burst cleanup normalizes task count."""
        stressed_metrics = {
            "cpu_percent": 22.0,
            "ram_percent": 82.0,
            "disk_percent": 3.5,
            "disk_write_mbs": 1.0,
            "disk_read_mbs": 0.5,
            "process_count": 365.0,
            "ctx_switches_per_sec": 38000.0,
            "page_faults_per_sec": 1200.0,
            "swap_percent": 4.0,
        }

        res = self.engine.simulate_recovery(
            current_metrics=stressed_metrics,
            action_type="CLEAN_ORPHANED_WORKERS",
            current_risk=0.65,
        )

        self.assertLess(res.metrics_after["process_count"], res.metrics_before["process_count"])
        self.assertGreaterEqual(res.health_after, res.health_before)

    def test_safe_execution_guardrails_rejects_unconfirmed_kill(self):
        """Verifies process termination without user confirmation is rejected by policy."""
        res = self.engine.execute_safe_action(
            action_type="CLEAN_ORPHANED_WORKERS",
            user_confirmed=False,
        )
        self.assertFalse(res["success"])
        self.assertIn("user_confirmed=True", res["error"])

    def test_safe_execution_guardrails_protects_critical_os_processes(self):
        """Verifies engine refuses to terminate protected system processes even if confirmed."""
        # Find PID of a protected system process (e.g. explorer.exe or current process)
        import os
        my_pid = os.getpid()  # python.exe is in the protected list

        res = self.engine.execute_safe_action(
            action_type="CLEAN_ORPHANED_WORKERS",
            target_pid=my_pid,
            user_confirmed=True,
        )
        self.assertFalse(res["success"])
        self.assertIn("Refusing to terminate critical operating system process", res["error"])

    def test_working_set_trimming_execution_safety(self):
        """Verifies executing memory working set trimming completes safely."""
        res = self.engine.execute_safe_action(action_type="TRIM_MEMORY_WORKING_SETS")
        self.assertTrue(res["success"])
        self.assertIn("trimmed memory working sets", res["message"].lower())

    def test_simulate_recovery_api_endpoint(self):
        """Verifies POST /api/v1/recovery/{device_id}/simulate returns trajectory and persists log."""
        # Ingest a metric snapshot first
        agent = OSMonitoringAgent(AgentConfig())
        live_payload = agent.sample_all()
        live_payload["device_id"] = self.test_device_id

        headers = {"X-Device-Key": self.valid_key}
        self.client.post("/api/v1/metrics/ingest", json=live_payload, headers=headers)

        # Call simulation endpoint
        sim_payload = {
            "action_type": "TRIM_MEMORY_WORKING_SETS",
        }
        res = self.client.post(f"/api/v1/recovery/{self.test_device_id}/simulate", json=sim_payload)
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertEqual(data["status"], "success")
        self.assertEqual(data["device_id"], self.test_device_id)

        sim = data["simulation"]
        self.assertTrue(sim["is_simulated"])
        self.assertIn("health_before", sim)
        self.assertIn("health_after", sim)
        self.assertIn("health_delta", sim)
        self.assertIn("safety_guarantee", sim)

        # Verify simulation is persisted to recovery_logs
        hist_res = self.client.get(f"/api/v1/recovery/{self.test_device_id}/history")
        self.assertEqual(hist_res.status_code, 200)
        hist_data = hist_res.json()
        self.assertGreaterEqual(hist_data["count"], 1)
        first_log = hist_data["history"][0]
        self.assertTrue(first_log["is_simulated"])
        self.assertIn("SIMULATE", first_log["action_name"])

    def test_execute_recovery_api_endpoint(self):
        """Verifies POST /api/v1/recovery/{device_id}/execute safely runs non-destructive action."""
        exec_payload = {
            "action_type": "TRIM_MEMORY_WORKING_SETS",
            "user_confirmed": True,
        }
        res = self.client.post(f"/api/v1/recovery/{self.test_device_id}/execute", json=exec_payload)
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertEqual(data["status"], "success")
        self.assertTrue(data["execution"]["success"])


if __name__ == "__main__":
    unittest.main()

