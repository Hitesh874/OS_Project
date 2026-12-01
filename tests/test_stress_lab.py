"""
AI-OS Doctor - OS Stress Lab API Test Suite
Verifies synthetic failure injection triggers, safety timeout caps,
real-time status polling, and emergency abort routines.
"""

import sys
import time
import unittest
from pathlib import Path

# Add project root to sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from fastapi.testclient import TestClient
from backend.app.main import app
from backend.app.database.session import init_db
from backend.app.services.stress_lab_service import StressLabManager


class TestStressLabAPI(unittest.TestCase):
    """Test suite for the OS Stress Lab API and execution manager."""

    @classmethod
    def setUpClass(cls):
        init_db()
        cls.client = TestClient(app)

    def tearDown(self):
        # Guarantee any lingering stress test is stopped
        self.client.post("/api/v1/stress-lab/stop")

    def test_invalid_stress_type_rejected(self):
        """Verifies unrecognized stress type returns HTTP 400."""
        payload = {"test_type": "NON_EXISTENT_WORKLOAD", "duration_seconds": 5.0}
        res = self.client.post("/api/v1/stress-lab/trigger", json=payload)
        self.assertEqual(res.status_code, 400)
        self.assertIn("Unsupported stress type", res.json()["detail"])

    def test_trigger_cpu_stress_and_status(self):
        """Verifies triggering CPU stress updates status to active."""
        payload = {"test_type": "CPU", "duration_seconds": 3.0}
        res = self.client.post("/api/v1/stress-lab/trigger", json=payload)
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertEqual(data["status"], "success")
        self.assertEqual(data["data"]["test_type"], "CPU")

        # Poll status
        status_res = self.client.get("/api/v1/stress-lab/status")
        self.assertEqual(status_res.status_code, 200)
        st = status_res.json()
        self.assertTrue(st["is_active"])
        self.assertEqual(st["current_test"], "CPU")
        self.assertGreater(st["remaining_seconds"], 0.0)

    def test_emergency_stop_stress_test(self):
        """Verifies POST /api/v1/stress-lab/stop terminates active workloads immediately."""
        # Trigger workload
        self.client.post("/api/v1/stress-lab/trigger", json={"test_type": "MEMORY", "duration_seconds": 5.0})

        # Immediately abort
        stop_res = self.client.post("/api/v1/stress-lab/stop")
        self.assertEqual(stop_res.status_code, 200)
        stop_data = stop_res.json()
        self.assertEqual(stop_data["status"], "success")

        # Poll status - should now be inactive
        status_res = self.client.get("/api/v1/stress-lab/status")
        self.assertEqual(status_res.status_code, 200)
        st = status_res.json()
        self.assertFalse(st["is_active"])

    def test_trigger_disk_stress_and_abort(self):
        """Verifies triggering disk stress and clean abort."""
        payload = {"test_type": "DISK", "duration_seconds": 2.5}
        res = self.client.post("/api/v1/stress-lab/trigger", json=payload)
        self.assertEqual(res.status_code, 200)

        # Stop cleanly
        stop_res = self.client.post("/api/v1/stress-lab/stop")
        self.assertEqual(stop_res.status_code, 200)

    def test_trigger_burst_stress_and_abort(self):
        """Verifies triggering process burst stress and clean abort."""
        payload = {"test_type": "BURST", "duration_seconds": 2.5}
        res = self.client.post("/api/v1/stress-lab/trigger", json=payload)
        self.assertEqual(res.status_code, 200)

        # Stop cleanly
        stop_res = self.client.post("/api/v1/stress-lab/stop")
        self.assertEqual(stop_res.status_code, 200)


if __name__ == "__main__":
    unittest.main()

