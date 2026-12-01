"""
AI-OS Doctor - Phase 6 Simulation & Data Collection Test Suite
Verifies synthetic workload generators, auto-release safety, and empirical dataset collection.
"""

import csv
import os
import sys
import tempfile
import unittest
from pathlib import Path

# Add project root to sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from simulations.stress_cpu import run_cpu_stress
from simulations.stress_memory import run_memory_stress
from simulations.stress_disk import run_disk_stress
from simulations.stress_burst import run_burst_stress
from ml.synthetic.collect_benchmark_data import BenchmarkDataCollector, FIELDNAMES


class TestSimulationsAndDataCollection(unittest.TestCase):
    """Verifies that synthetic benchmark routines are controlled, safe, and produce labeled data."""

    def test_cpu_stress_execution(self):
        """Verifies CPU stress runs for brief test duration and terminates cleanly."""
        success = run_cpu_stress(duration=2.0, workers=2)
        self.assertTrue(success)

    def test_memory_stress_execution(self):
        """Verifies memory pressure allocates and safely reclaims RAM."""
        success = run_memory_stress(target_mb=128, duration=2.0)
        self.assertTrue(success)

    def test_disk_stress_execution(self):
        """Verifies disk I/O thrashing runs and unlinks temporary benchmark files."""
        success = run_disk_stress(duration=2.0, total_mb=20)
        self.assertTrue(success)

    def test_burst_stress_execution(self):
        """Verifies child process burst spawns safely and exits cleanly."""
        success = run_burst_stress(process_count=3, duration=2.0)
        self.assertTrue(success)

    def test_benchmark_data_collection(self):
        """Verifies that the dataset collector captures valid labeled telemetry rows into CSV."""
        with tempfile.TemporaryDirectory() as temp_dir:
            temp_csv = Path(temp_dir) / "test_benchmark.csv"
            collector = BenchmarkDataCollector(output_path=temp_csv)

            # Sample 4 normal rows and 2 stress rows
            with open(temp_csv, "w", newline="", encoding="utf-8") as f:
                writer = csv.DictWriter(f, fieldnames=FIELDNAMES)
                writer.writeheader()
                collector._sample_and_record(
                    writer, f, "NORMAL", 0, 0.05, "Normal",
                    samples_count=3, interval=0.2
                )
                collector._sample_and_record(
                    writer, f, "CPU_STRESS", 1, 0.88, "CPU Saturation",
                    samples_count=2, interval=0.2
                )

            # Verify file contents
            self.assertTrue(temp_csv.is_file())
            self.assertGreater(os.path.getsize(temp_csv), 0)

            with open(temp_csv, "r", encoding="utf-8") as f:
                reader = list(csv.DictReader(f))
                self.assertEqual(len(reader), 5)
                # Check column keys
                for key in FIELDNAMES:
                    self.assertIn(key, reader[0])
                # Check ground truth label values
                self.assertEqual(reader[0]["workload_type"], "NORMAL")
                self.assertEqual(reader[0]["is_anomaly"], "0")
                self.assertEqual(reader[3]["workload_type"], "CPU_STRESS")
                self.assertEqual(reader[3]["is_anomaly"], "1")


if __name__ == "__main__":
    unittest.main()

