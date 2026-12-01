"""
AI-OS Doctor - Phase 8 ML Degradation Prediction Test Suite
Verifies supervised Random Forest prediction, probability calibration, risk level categorization, and latency.
"""

import sys
import time
import unittest
from pathlib import Path

# Add project root to sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from ml.inference.degradation_predictor import DegradationPredictor


class TestMLDegradationPrediction(unittest.TestCase):
    """Verifies that the Random Forest model accurately predicts performance degradation risks."""

    @classmethod
    def setUpClass(cls):
        cls.predictor = DegradationPredictor()

    def test_model_loaded(self):
        """Verifies that the serialized Random Forest champion model is loaded."""
        self.assertIsNotNone(self.predictor.model)

    def test_risk_probability_bounds(self):
        """Verifies output probabilities and risk percentages fall within bounded ranges."""
        sample_payload = {
            "cpu_percent": 30.0,
            "ram_percent": 65.0,
            "disk_percent": 45.0,
            "disk_write_mbs": 2.0,
            "disk_read_mbs": 0.5,
            "net_sent_kbs": 5.0,
            "net_recv_kbs": 10.0,
            "process_count": 315,
            "ctx_switches_per_sec": 30000.0,
            "page_faults_per_sec": 15.0,
        }
        res = self.predictor.predict_risk(sample_payload)

        self.assertIn("degradation_risk", res)
        self.assertIn("risk_level", res)
        self.assertIn("probability", res)
        self.assertTrue(0.0 <= res["probability"] <= 1.0)
        self.assertTrue(0.0 <= res["degradation_risk"] <= 100.0)
        self.assertIn(res["risk_level"], ["LOW", "MODERATE", "CRITICAL"])
        self.assertIsInstance(res["top_risk_factors"], list)

    def test_degraded_state_yields_high_risk(self):
        """Verifies that severe CPU and page-thrashing hardware load triggers elevated degradation risk."""
        stress_payload = {
            "cpu_percent": 100.0,
            "ram_percent": 96.0,
            "disk_percent": 85.0,
            "disk_write_mbs": 260.0,
            "disk_read_mbs": 50.0,
            "net_sent_kbs": 10.0,
            "net_recv_kbs": 20.0,
            "process_count": 325,
            "ctx_switches_per_sec": 200000.0,
            "page_faults_per_sec": 2500.0,
        }
        res = self.predictor.predict_risk(stress_payload)
        # Should flag as MODERATE or CRITICAL
        self.assertIn(res["risk_level"], ["MODERATE", "CRITICAL"])
        self.assertGreaterEqual(res["degradation_risk"], 50.0)
        # Check risk factors detected
        self.assertTrue(any("CPU" in factor for factor in res["top_risk_factors"]))

    def test_healthy_state_yields_low_risk(self):
        """Verifies that a stable baseline load predicts low degradation risk."""
        healthy_payload = {
            "cpu_percent": 15.0,
            "ram_percent": 50.0,
            "disk_percent": 0.4,
            "disk_write_mbs": 0.2,
            "disk_read_mbs": 0.0,
            "net_sent_kbs": 1.0,
            "net_recv_kbs": 2.0,
            "process_count": 315,
            "ctx_switches_per_sec": 20000.0,
            "page_faults_per_sec": 5.0,
        }
        res = self.predictor.predict_risk(healthy_payload)
        self.assertLess(res["degradation_risk"], 60.0)

    def test_inference_latency(self):
        """Verifies that degradation prediction satisfies sub-25ms execution budget."""
        payload = {"cpu_percent": 25.0, "ram_percent": 60.0, "disk_percent": 50.0, "process_count": 315}
        # Warmup execution
        self.predictor.predict_risk(payload)
        t0 = time.time()
        _ = self.predictor.predict_risk(payload)
        latency_ms = (time.time() - t0) * 1000.0
        self.assertLess(latency_ms, 25.0)


if __name__ == "__main__":
    unittest.main()
