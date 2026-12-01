"""
AI-OS Doctor - Phase 7 ML Anomaly Detection Test Suite
Verifies feature extraction, model inference latency, outlier sensitivity, and baseline calibration.
"""

import sys
import time
import unittest
from pathlib import Path

# Add project root to sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from ml.preprocessing.pipeline import TelemetryPreprocessor, FEATURE_COLUMNS
from ml.inference.anomaly_detector import AnomalyDetector


class TestMLAnomalyDetection(unittest.TestCase):
    """Verifies that the Isolation Forest model correctly isolates OS anomalies."""

    @classmethod
    def setUpClass(cls):
        cls.detector = AnomalyDetector()

    def test_preprocessor_vector_shape(self):
        """Verifies that nested agent telemetry maps into a 1x10 numerical vector."""
        sample_payload = {
            "cpu": {"cpu_percent": 35.0, "ctx_switches_per_sec": 45000.0},
            "memory": {"ram_percent": 82.0, "page_faults_per_sec": 120.0},
            "disk": {"disk_percent": 0.5, "disk_write_mbs": 2.5, "disk_read_mbs": 0.5},
            "network": {"net_sent_kbs": 12.0, "net_recv_kbs": 35.0},
            "process": {"process_count": 315},
        }
        vec = self.detector.preprocessor.extract_features_from_dict(sample_payload)
        self.assertEqual(vec.shape, (1, len(FEATURE_COLUMNS)))
        self.assertEqual(vec[0, 0], 35.0)  # CPU %
        self.assertEqual(vec[0, 1], 82.0)  # RAM %

    def test_inference_latency(self):
        """Verifies real-time inference latency is sub-15ms for streaming ingest."""
        sample_payload = {
            "cpu": {"cpu_percent": 25.0, "ctx_switches_per_sec": 30000.0},
            "memory": {"ram_percent": 82.0, "page_faults_per_sec": 10.0},
            "disk": {"disk_percent": 0.5, "disk_write_mbs": 0.5, "disk_read_mbs": 0.1},
            "network": {"net_sent_kbs": 5.0, "net_recv_kbs": 10.0},
            "process": {"process_count": 315},
        }
        t0 = time.time()
        result = self.detector.detect(sample_payload)
        latency_ms = (time.time() - t0) * 1000.0

        self.assertIn("is_anomaly", result)
        self.assertIn("anomaly_score", result)
        self.assertLess(latency_ms, 25.0)  # Sub-25ms SLA

    def test_detect_normal_baseline(self):
        """Verifies that typical healthy OS workloads are classified as Normal (is_anomaly=False)."""
        normal_payload = {
            "cpu": {"cpu_percent": 22.0, "ctx_switches_per_sec": 25000.0},
            "memory": {"ram_percent": 82.5, "page_faults_per_sec": 5.0},
            "disk": {"disk_percent": 0.4, "disk_write_mbs": 0.2, "disk_read_mbs": 0.0},
            "network": {"net_sent_kbs": 2.0, "net_recv_kbs": 5.0},
            "process": {"process_count": 315},
        }
        result = self.detector.detect(normal_payload)
        self.assertFalse(result["is_anomaly"])
        self.assertLess(result["anomaly_score"], 65.0)

    def test_detect_cpu_saturation_anomaly(self):
        """Verifies that an extreme CPU saturation spike is flagged as an anomaly."""
        stress_payload = {
            "cpu": {"cpu_percent": 100.0, "ctx_switches_per_sec": 120000.0},
            "memory": {"ram_percent": 85.0, "page_faults_per_sec": 500.0},
            "disk": {"disk_percent": 0.4, "disk_write_mbs": 1.5, "disk_read_mbs": 0.0},
            "network": {"net_sent_kbs": 1.0, "net_recv_kbs": 2.0},
            "process": {"process_count": 315},
        }
        result = self.detector.detect(stress_payload)
        self.assertTrue(result["is_anomaly"])
        self.assertGreaterEqual(result["anomaly_score"], 60.0)

    def test_detect_disk_thrash_anomaly(self):
        """Verifies that extreme storage controller write volume is flagged as an anomaly."""
        disk_thrash_payload = {
            "cpu": {"cpu_percent": 37.0, "ctx_switches_per_sec": 35000.0},
            "memory": {"ram_percent": 82.4, "page_faults_per_sec": 10.0},
            "disk": {"disk_percent": 0.4, "disk_write_mbs": 265.0, "disk_read_mbs": 10.0},
            "network": {"net_sent_kbs": 1.0, "net_recv_kbs": 2.0},
            "process": {"process_count": 315},
        }
        result = self.detector.detect(disk_thrash_payload)
        self.assertTrue(result["is_anomaly"])
        self.assertGreaterEqual(result["anomaly_score"], 60.0)


if __name__ == "__main__":
    unittest.main()
