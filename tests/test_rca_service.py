"""
AI-OS Doctor - Root-Cause Analysis (RCA Engine) & Health Service Unit Test Suite
Verifies statistical Z-score calculations, domain bottleneck attributions,
process correlations, confidence calibrations, and sub-5ms diagnostic latencies.
"""

import sys
import time
import unittest
from pathlib import Path

# Add project root to sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from backend.app.services.rca_service import RootCauseAnalysisEngine, BaselineProfile
from backend.app.services.health_service import OSHealthService


class TestRootCauseAnalysis(unittest.TestCase):
    """Test suite for the RootCauseAnalysisEngine and OSHealthService."""

    def setUp(self):
        self.rca_engine = RootCauseAnalysisEngine()
        self.health_service = OSHealthService()
        self.dummy_processes = [
            {"pid": 1042, "name": "stress_worker.exe", "cpu_percent": 68.4, "memory_percent": 4.2, "status": "running"},
            {"pid": 5820, "name": "mem_hog.exe", "cpu_percent": 1.2, "memory_percent": 28.5, "status": "running"},
            {"pid": 9100, "name": "system_idle.exe", "cpu_percent": 0.1, "memory_percent": 0.5, "status": "sleeping"},
        ]

    def test_z_score_baseline_computation(self):
        """Verifies Z-score calculation maps baseline input to approximately zero."""
        baseline_input = {
            "cpu_percent": 26.5,
            "ram_percent": 82.8,
            "disk_percent": 3.5,
            "disk_write_mbs": 3.9,
            "process_count": 327.6,
        }
        z_scores = self.rca_engine.compute_z_scores(baseline_input)
        for metric, z in z_scores.items():
            self.assertAlmostEqual(z, 0.0, places=1, msg=f"Metric {metric} baseline Z-score should be ~0")

    def test_normal_operating_parameters_diagnosis(self):
        """Verifies nominal hardware workload is diagnosed as Normal with high confidence."""
        normal_telemetry = {
            "cpu_percent": 24.0,
            "ram_percent": 81.5,
            "disk_percent": 3.5,
            "disk_write_mbs": 1.2,
            "disk_read_mbs": 0.8,
            "net_sent_kbs": 45.0,
            "net_recv_kbs": 250.0,
            "process_count": 326.0,
            "ctx_switches_per_sec": 35000.0,
            "page_faults_per_sec": 950.0,
            "swap_percent": 4.0,
        }
        diagnosis = self.rca_engine.diagnose(
            telemetry=normal_telemetry,
            top_processes=self.dummy_processes,
            is_ml_anomaly=False,
            degradation_risk=0.05,
        )

        self.assertFalse(diagnosis.is_anomaly)
        self.assertEqual(diagnosis.category, "NORMAL")
        self.assertEqual(diagnosis.probable_cause, "Normal Operating Parameters")
        self.assertGreaterEqual(diagnosis.confidence, 0.85)
        self.assertIn("healthy", diagnosis.recommended_action_hints[0].lower())

    def test_cpu_saturation_diagnosis(self):
        """Verifies elevated CPU telemetry is correctly attributed to CPU Compute Saturation."""
        cpu_spike_telemetry = {
            "cpu_percent": 94.5,
            "ram_percent": 82.0,
            "disk_percent": 3.5,
            "disk_write_mbs": 2.0,
            "disk_read_mbs": 1.0,
            "net_sent_kbs": 50.0,
            "net_recv_kbs": 300.0,
            "process_count": 328.0,
            "ctx_switches_per_sec": 85000.0,
            "page_faults_per_sec": 1100.0,
            "swap_percent": 4.0,
        }
        diagnosis = self.rca_engine.diagnose(
            telemetry=cpu_spike_telemetry,
            top_processes=self.dummy_processes,
            is_ml_anomaly=True,
            degradation_risk=0.88,
        )

        self.assertTrue(diagnosis.is_anomaly)
        self.assertEqual(diagnosis.category, "CPU")
        self.assertEqual(diagnosis.probable_cause, "CPU Compute Saturation")
        self.assertGreaterEqual(diagnosis.confidence, 0.70)
        self.assertGreaterEqual(len(diagnosis.contributing_factors), 1)

        # Check process attribution identified stress_worker.exe
        suspect_names = [s["name"] for s in diagnosis.suspect_processes]
        self.assertIn("stress_worker.exe", suspect_names)

    def test_memory_pressure_diagnosis(self):
        """Verifies RAM saturation with high page faults is attributed to Memory Pressure."""
        mem_pressure_telemetry = {
            "cpu_percent": 28.0,
            "ram_percent": 95.5,
            "disk_percent": 3.5,
            "disk_write_mbs": 4.5,
            "disk_read_mbs": 2.0,
            "net_sent_kbs": 60.0,
            "net_recv_kbs": 400.0,
            "process_count": 328.0,
            "ctx_switches_per_sec": 38000.0,
            "page_faults_per_sec": 28000.0,
            "swap_percent": 15.0,
        }
        diagnosis = self.rca_engine.diagnose(
            telemetry=mem_pressure_telemetry,
            top_processes=self.dummy_processes,
            is_ml_anomaly=True,
            degradation_risk=0.82,
        )

        self.assertTrue(diagnosis.is_anomaly)
        self.assertEqual(diagnosis.category, "MEMORY")
        self.assertEqual(diagnosis.probable_cause, "Memory Pressure & Thrashing")
        self.assertGreaterEqual(diagnosis.confidence, 0.75)

        # Check process attribution identified mem_hog.exe
        suspect_names = [s["name"] for s in diagnosis.suspect_processes]
        self.assertIn("mem_hog.exe", suspect_names)

    def test_disk_io_bottleneck_diagnosis(self):
        """Verifies high disk write/read throughput is attributed to Disk I/O Bottleneck."""
        disk_thrash_telemetry = {
            "cpu_percent": 32.0,
            "ram_percent": 82.5,
            "disk_percent": 15.0,
            "disk_write_mbs": 115.0,
            "disk_read_mbs": 42.0,
            "net_sent_kbs": 60.0,
            "net_recv_kbs": 300.0,
            "process_count": 328.0,
            "ctx_switches_per_sec": 42000.0,
            "page_faults_per_sec": 18000.0,
            "swap_percent": 4.0,
        }
        diagnosis = self.rca_engine.diagnose(
            telemetry=disk_thrash_telemetry,
            top_processes=self.dummy_processes,
            is_ml_anomaly=True,
            degradation_risk=0.74,
        )

        self.assertTrue(diagnosis.is_anomaly)
        self.assertEqual(diagnosis.category, "DISK")
        self.assertEqual(diagnosis.probable_cause, "Disk I/O Bottleneck")

    def test_process_burst_diagnosis(self):
        """Verifies sudden surge in task count is attributed to Process Proliferation."""
        proc_burst_telemetry = {
            "cpu_percent": 22.0,
            "ram_percent": 82.5,
            "disk_percent": 3.5,
            "disk_write_mbs": 0.5,
            "disk_read_mbs": 0.2,
            "net_sent_kbs": 50.0,
            "net_recv_kbs": 200.0,
            "process_count": 365.0,  # ~38 processes above baseline
            "ctx_switches_per_sec": 38000.0,
            "page_faults_per_sec": 1200.0,
            "swap_percent": 4.0,
        }
        diagnosis = self.rca_engine.diagnose(
            telemetry=proc_burst_telemetry,
            top_processes=self.dummy_processes,
            is_ml_anomaly=True,
            degradation_risk=0.65,
        )

        self.assertTrue(diagnosis.is_anomaly)
        self.assertEqual(diagnosis.category, "PROCESS")
        self.assertEqual(diagnosis.probable_cause, "Process Proliferation & Thrashing")

    def test_transparent_health_scoring(self):
        """Verifies OSHealthService calculations, stability bounds, and penalty audits."""
        # 1. Clean nominal telemetry
        clean_telemetry = {
            "cpu_percent": 15.0,
            "ram_percent": 70.0,
            "disk_percent": 40.0,
            "disk_write_mbs": 2.0,
            "disk_read_mbs": 1.0,
            "process_count": 320.0,
        }
        clean_report = self.health_service.calculate_health(clean_telemetry)
        self.assertEqual(clean_report.overall_score, 100)
        self.assertEqual(clean_report.grade, "A")
        self.assertEqual(clean_report.status_label, "OPTIMAL")
        self.assertEqual(len(clean_report.itemized_penalties), 0)

        # 2. Stressed telemetry
        stressed_telemetry = {
            "cpu_percent": 88.0,
            "ram_percent": 92.0,
            "disk_percent": 85.0,
            "disk_write_mbs": 45.0,
            "disk_read_mbs": 10.0,
            "process_count": 360.0,
        }
        stressed_report = self.health_service.calculate_health(
            stressed_telemetry,
            is_anomaly=True,
            anomaly_score=0.85,
            degradation_risk=0.90,
        )
        self.assertLess(stressed_report.overall_score, 60)
        self.assertIn(stressed_report.grade, ["D", "F"])
        self.assertGreaterEqual(len(stressed_report.itemized_penalties), 4)

    def test_rca_execution_latency(self):
        """Verifies single-snapshot RCA execution latency is under 5 milliseconds."""
        sample = {
            "cpu_percent": 82.0,
            "ram_percent": 89.0,
            "disk_percent": 10.0,
            "disk_write_mbs": 15.0,
            "disk_read_mbs": 5.0,
            "net_sent_kbs": 100.0,
            "net_recv_kbs": 400.0,
            "process_count": 330.0,
            "ctx_switches_per_sec": 45000.0,
            "page_faults_per_sec": 3000.0,
            "swap_percent": 5.0,
        }
        # Warmup
        self.rca_engine.diagnose(sample, self.dummy_processes, True, 0.7)

        start = time.perf_counter()
        iters = 50
        for _ in range(iters):
            self.rca_engine.diagnose(sample, self.dummy_processes, True, 0.7)
        elapsed_ms = ((time.perf_counter() - start) / iters) * 1000.0

        print(f"\n[+] RCA Engine Diagnostic Latency: {elapsed_ms:.3f} ms per evaluation")
        self.assertLess(elapsed_ms, 5.0, f"RCA inference exceeded 5ms latency: {elapsed_ms:.2f}ms")


if __name__ == "__main__":
    unittest.main()

