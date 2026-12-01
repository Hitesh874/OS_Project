"""
AI-OS Doctor - Phase 2 Agent Test Suite
Verifies telemetry collectors, data sanitization, buffer resilience, and integrated payload structure.
"""

import gc
import os
import sys
import tempfile
import time
import unittest
from pathlib import Path

# Add project root to sys.path so modules can be imported directly
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from agent.collectors import (
    CPUCollector,
    MemoryCollector,
    DiskCollector,
    ProcessCollector,
    NetworkCollector,
)
from agent.config import AgentConfig
from agent.buffer import OfflineBuffer
from agent.agent import OSMonitoringAgent


class TestAgentCollectors(unittest.TestCase):
    """Verifies that individual hardware probes return validated metrics."""

    def test_cpu_collector(self):
        collector = CPUCollector()
        data = collector.collect()
        self.assertIn("cpu_percent", data)
        self.assertIsInstance(data["cpu_percent"], float)
        self.assertTrue(0.0 <= data["cpu_percent"] <= 100.0)
        self.assertGreater(data["logical_cores"], 0)
        self.assertGreaterEqual(data["ctx_switches_per_sec"], 0.0)

    def test_memory_collector(self):
        collector = MemoryCollector()
        data = collector.collect()
        self.assertIn("ram_percent", data)
        self.assertIsInstance(data["ram_percent"], float)
        self.assertTrue(0.0 <= data["ram_percent"] <= 100.0)
        self.assertGreater(data["ram_total_mb"], 0)
        self.assertGreater(data["ram_used_mb"], 0)
        self.assertGreaterEqual(data["page_faults_per_sec"], 0.0)

    def test_disk_collector(self):
        collector = DiskCollector()
        data = collector.collect()
        self.assertIn("disk_percent", data)
        self.assertIsInstance(data["disk_percent"], float)
        self.assertTrue(0.0 <= data["disk_percent"] <= 100.0)
        self.assertGreater(data["disk_total_gb"], 0)
        self.assertGreaterEqual(data["disk_read_mbs"], 0.0)
        self.assertGreaterEqual(data["disk_write_mbs"], 0.0)

    def test_process_collector(self):
        collector = ProcessCollector(limit=5)
        data = collector.collect()
        self.assertIn("process_count", data)
        self.assertGreater(data["process_count"], 0)
        self.assertIn("top_processes", data)
        self.assertIsInstance(data["top_processes"], list)
        self.assertLessEqual(len(data["top_processes"]), 5)
        
        # Verify privacy sanitization on process names
        if data["top_processes"]:
            sample = data["top_processes"][0]
            self.assertIn("pid", sample)
            self.assertIn("name", sample)
            self.assertIn("cpu_percent", sample)
            self.assertIn("memory_percent", sample)
            # Ensure name is a basename, not an absolute path with drive letters / slashes
            self.assertNotIn("\\", sample["name"])
            self.assertNotIn("/", sample["name"])

    def test_network_collector(self):
        collector = NetworkCollector()
        data = collector.collect()
        self.assertIn("net_sent_kbs", data)
        self.assertGreaterEqual(data["net_sent_kbs"], 0.0)
        self.assertGreaterEqual(data["net_recv_kbs"], 0.0)
        self.assertGreaterEqual(data["tcp_connections_count"], 0)


class TestOfflineBuffer(unittest.TestCase):
    """Verifies SQLite offline spooling and replay behavior."""

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp_dir.name) / "test_buffer.db"
        self.buffer = OfflineBuffer(self.db_path, max_records=10)

    def tearDown(self):
        del self.buffer
        gc.collect()
        time.sleep(0.05)
        try:
            self.temp_dir.cleanup()
        except PermissionError:
            time.sleep(0.2)
            try:
                self.temp_dir.cleanup()
            except Exception:
                pass

    def test_push_peek_remove_cycle(self):
        self.assertEqual(self.buffer.count(), 0)

        # 1. Push payload
        payload = {"test_metric": 42.5, "device_id": "test-device"}
        success = self.buffer.push(payload)
        self.assertTrue(success)
        self.assertEqual(self.buffer.count(), 1)

        # 2. Peek payload
        items = self.buffer.peek(limit=5)
        self.assertEqual(len(items), 1)
        row_id, retrieved = items[0]
        self.assertEqual(retrieved["test_metric"], 42.5)

        # 3. Remove payload
        removed_count = self.buffer.remove([row_id])
        self.assertEqual(removed_count, 1)
        self.assertEqual(self.buffer.count(), 0)

    def test_capacity_enforcement(self):
        # Push 15 records into buffer with max_records=10
        for i in range(15):
            self.buffer.push({"index": i})

        # Buffer should have capped at 10
        self.assertLessEqual(self.buffer.count(), 10)


class TestIntegratedAgent(unittest.TestCase):
    """Verifies the integrated agent loop and full payload schema."""

    def test_sample_all_payload_schema(self):
        config = AgentConfig()
        agent = OSMonitoringAgent(config)
        payload = agent.sample_all()

        # Check top-level envelope
        required_keys = ["timestamp", "device_id", "cpu", "memory", "disk", "process", "network"]
        for key in required_keys:
            self.assertIn(key, payload)

        self.assertIsInstance(payload["cpu"], dict)
        self.assertIsInstance(payload["memory"], dict)
        self.assertIsInstance(payload["disk"], dict)
        self.assertIsInstance(payload["process"], dict)
        self.assertIsInstance(payload["network"], dict)


if __name__ == "__main__":
    unittest.main()
