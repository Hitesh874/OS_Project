"""
AI-OS Doctor - Backend API & Dashboard Test Suite
Verifies health check, authentication security, telemetry ingestion, query routes, web dashboard, and AI diagnostics.
"""

import sys
import unittest
from pathlib import Path

# Add project root to sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from fastapi.testclient import TestClient
from backend.app.main import app
from backend.app.database.session import init_db
from backend.app.core.config import settings
from agent.agent import OSMonitoringAgent
from agent.config import AgentConfig


class TestBackendAPI(unittest.TestCase):
    """Integration test suite for FastAPI backend routes, dashboard, and AI services."""

    @classmethod
    def setUpClass(cls):
        # Guarantee database tables exist for tests
        init_db()
        cls.client = TestClient(app)
        cls.valid_key = settings.AGENT_INGESTION_KEY
        cls.test_device_id = "test-device-uuid-12345"

    def test_root_redirect_to_dashboard(self):
        """Verifies root endpoint redirects to Web Dashboard."""
        response = self.client.get("/", follow_redirects=False)
        self.assertEqual(response.status_code, 307)
        self.assertEqual(response.headers["location"], "/dashboard")

    def test_serve_dashboard_html(self):
        """Verifies GET /dashboard serves the web dashboard HTML."""
        response = self.client.get("/dashboard")
        self.assertEqual(response.status_code, 200)
        self.assertIn("text/html", response.headers["content-type"])
        self.assertIn("AI-OS Doctor", response.text)
        self.assertIn("OS Health Index", response.text)

    def test_health_check_endpoint(self):
        """Verifies public health endpoint returns 200 OK and expected structure."""
        response = self.client.get("/api/v1/health")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["status"], "healthy")
        self.assertEqual(data["app_name"], settings.APP_NAME)
        self.assertIn("timestamp", data)

    def test_ingest_without_auth_header(self):
        """Verifies ingestion rejects requests lacking X-Device-Key with 401."""
        valid_body = {
            "timestamp": "2026-11-10T12:00:00Z",
            "device_id": self.test_device_id,
            "cpu": {"cpu_percent": 10.0, "cpu_freq_mhz": 2400.0, "logical_cores": 4, "ctx_switches_per_sec": 1000.0, "interrupts_per_sec": 500.0},
            "memory": {"ram_percent": 40.0, "ram_used_mb": 4000.0, "ram_total_mb": 16000.0, "swap_percent": 0.0, "page_faults_per_sec": 0.0},
            "disk": {"disk_percent": 50.0, "disk_used_gb": 100.0, "disk_total_gb": 200.0, "disk_read_mbs": 0.0, "disk_write_mbs": 0.0},
            "process": {"process_count": 100, "top_processes": []},
            "network": {"net_sent_kbs": 0.0, "net_recv_kbs": 0.0, "tcp_connections_count": 5},
        }
        response = self.client.post("/api/v1/metrics/ingest", json=valid_body)
        self.assertEqual(response.status_code, 401)
        self.assertIn("Missing 'X-Device-Key'", response.json()["detail"])

    def test_ingest_with_invalid_auth_header(self):
        """Verifies ingestion rejects forged X-Device-Key with 401."""
        valid_body = {
            "timestamp": "2026-11-10T12:00:00Z",
            "device_id": self.test_device_id,
            "cpu": {"cpu_percent": 10.0, "cpu_freq_mhz": 2400.0, "logical_cores": 4, "ctx_switches_per_sec": 1000.0, "interrupts_per_sec": 500.0},
            "memory": {"ram_percent": 40.0, "ram_used_mb": 4000.0, "ram_total_mb": 16000.0, "swap_percent": 0.0, "page_faults_per_sec": 0.0},
            "disk": {"disk_percent": 50.0, "disk_used_gb": 100.0, "disk_total_gb": 200.0, "disk_read_mbs": 0.0, "disk_write_mbs": 0.0},
            "process": {"process_count": 100, "top_processes": []},
            "network": {"net_sent_kbs": 0.0, "net_recv_kbs": 0.0, "tcp_connections_count": 5},
        }
        headers = {"X-Device-Key": "wrong-secret-token"}
        response = self.client.post("/api/v1/metrics/ingest", json=valid_body, headers=headers)
        self.assertEqual(response.status_code, 401)
        self.assertIn("Invalid 'X-Device-Key'", response.json()["detail"])

    def test_live_agent_payload_ingestion(self):
        """Samples real live OS metrics using the Agent and posts directly to FastAPI."""
        agent = OSMonitoringAgent(AgentConfig())
        live_payload = agent.sample_all()

        headers = {"X-Device-Key": self.valid_key}
        response = self.client.post(
            "/api/v1/metrics/ingest",
            json=live_payload,
            headers=headers,
        )
        self.assertEqual(response.status_code, 201)
        resp_data = response.json()
        self.assertEqual(resp_data["status"], "success")
        self.assertEqual(resp_data["device_id"], live_payload["device_id"])

        # Test retrieving the ingested snapshot
        latest_res = self.client.get(f"/api/v1/metrics/{live_payload['device_id']}/latest")
        self.assertEqual(latest_res.status_code, 200)
        retrieved = latest_res.json()
        self.assertEqual(retrieved["device_id"], live_payload["device_id"])
        self.assertEqual(retrieved["cpu"]["cpu_percent"], live_payload["cpu"]["cpu_percent"])

        # Test retrieving process drilldown
        proc_res = self.client.get(f"/api/v1/metrics/{live_payload['device_id']}/processes")
        self.assertEqual(proc_res.status_code, 200)
        self.assertIsInstance(proc_res.json(), list)

        # Test retrieving time-series history
        hist_res = self.client.get(f"/api/v1/metrics/{live_payload['device_id']}/history?limit=10")
        self.assertEqual(hist_res.status_code, 200)
        self.assertGreaterEqual(len(hist_res.json()), 1)

    def test_ai_diagnostics_endpoint(self):
        """Verifies GET /api/v1/ai/{device_id}/diagnostics returns anomaly, degradation, and RCA predictions."""
        agent = OSMonitoringAgent(AgentConfig())
        live_payload = agent.sample_all()

        # Ingest payload first
        headers = {"X-Device-Key": self.valid_key}
        self.client.post("/api/v1/metrics/ingest", json=live_payload, headers=headers)

        # Call AI diagnostics
        diag_res = self.client.get(f"/api/v1/ai/{live_payload['device_id']}/diagnostics")
        self.assertEqual(diag_res.status_code, 200)
        diag = diag_res.json()

        self.assertEqual(diag["device_id"], live_payload["device_id"])
        self.assertIn("health_score", diag)
        self.assertIn("health_report", diag)

        # Verify Anomaly Detection payload
        self.assertIn("anomaly_detection", diag)
        self.assertIn("is_anomaly", diag["anomaly_detection"])
        self.assertIn("anomaly_score", diag["anomaly_detection"])

        # Verify Degradation Prediction payload
        self.assertIn("degradation_prediction", diag)
        self.assertIn("degradation_risk", diag["degradation_prediction"])
        self.assertIn("risk_level", diag["degradation_prediction"])
        self.assertIn("top_risk_factors", diag["degradation_prediction"])

        # Verify RCA and Recommendations
        self.assertIn("root_cause_analysis", diag)
        self.assertIn("probable_cause", diag["root_cause_analysis"])
        self.assertIn("recommendations", diag)
        self.assertIsInstance(diag["recommendations"], list)

    def test_ai_health_score_endpoint(self):
        """Verifies GET /api/v1/ai/{device_id}/health-score returns itemized transparency."""
        agent = OSMonitoringAgent(AgentConfig())
        live_payload = agent.sample_all()

        headers = {"X-Device-Key": self.valid_key}
        self.client.post("/api/v1/metrics/ingest", json=live_payload, headers=headers)

        res = self.client.get(f"/api/v1/ai/{live_payload['device_id']}/health-score")
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertEqual(data["device_id"], live_payload["device_id"])
        self.assertIn("report", data)
        self.assertIn("overall_score", data["report"])

    def test_ai_anomalies_history_endpoint(self):
        """Verifies GET /api/v1/ai/{device_id}/anomalies returns historical incident log."""
        agent = OSMonitoringAgent(AgentConfig())
        live_payload = agent.sample_all()

        headers = {"X-Device-Key": self.valid_key}
        self.client.post("/api/v1/metrics/ingest", json=live_payload, headers=headers)

        # Trigger diagnostic evaluation to ensure AIPrediction row is written
        self.client.get(f"/api/v1/ai/{live_payload['device_id']}/diagnostics")

        res = self.client.get(f"/api/v1/ai/{live_payload['device_id']}/anomalies")
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertEqual(data["device_id"], live_payload["device_id"])
        self.assertIn("incidents", data)

    def test_recovery_recommendations_endpoint(self):
        """Verifies GET /api/v1/recovery/{device_id}/recommendations returns active remediation plans."""
        agent = OSMonitoringAgent(AgentConfig())
        live_payload = agent.sample_all()

        headers = {"X-Device-Key": self.valid_key}
        self.client.post("/api/v1/metrics/ingest", json=live_payload, headers=headers)

        # Trigger diagnostics to populate recommendations
        self.client.get(f"/api/v1/ai/{live_payload['device_id']}/diagnostics")

        rec_res = self.client.get(f"/api/v1/recovery/{live_payload['device_id']}/recommendations")
        self.assertEqual(rec_res.status_code, 200)
        rec_data = rec_res.json()
        self.assertEqual(rec_data["status"], "success")
        self.assertEqual(rec_data["device_id"], live_payload["device_id"])
        self.assertIn("recommendations", rec_data)


if __name__ == "__main__":
    unittest.main()
