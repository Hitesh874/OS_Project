"""
AI-OS Doctor - Backend Diagnostics Scale, RCA Disk Calibration, Recovery Audit & Logs Test Suite
Uses isolated in-memory SQLite to verify backend route handlers and logging without touching live DB.
"""

import datetime
import sys
import unittest
import uuid
from pathlib import Path

# Add project root to sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.app.core.logging_config import get_logger, get_memory_log_handler
from backend.app.database.base import Base
from backend.app.models import AIPrediction, Device, RecoveryLog, SystemMetric
from backend.app.routes.ai import (
    get_device_anomalies,
    get_device_diagnostics,
    get_device_health_score,
)
from backend.app.routes.logs import clear_backend_logs, get_backend_logs
from backend.app.routes.metrics import (
    get_latest_metrics,
    get_metrics_history,
    ingest_telemetry,
    list_monitored_devices,
)
from backend.app.routes.recovery import (
    execute_safe_recovery,
    get_recovery_history,
    simulate_self_recovery,
)
from backend.app.schemas.metric import (
    CPUMetricsSchema,
    DeviceMetadataSchema,
    DiskMetricsSchema,
    MemoryMetricsSchema,
    NetworkMetricsSchema,
    ProcessItemSchema,
    ProcessMetricsSchema,
    TelemetryIngestRequest,
)
from backend.app.schemas.recovery import RecoveryExecuteRequest, RecoverySimulateRequest
from backend.app.services.recovery_service import SafeRecoveryEngine
from backend.app.services.stress_lab_service import StressLabManager


class TestBackendDiagnosticsAndLogs(unittest.TestCase):
    """Tests AI diagnostics calibration, recovery history/simulation, and backend logging."""

    @classmethod
    def setUpClass(cls):
        cls.engine = create_engine("sqlite:///:memory:", echo=False)
        cls.SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=cls.engine)
        Base.metadata.create_all(bind=cls.engine)

    def setUp(self):
        self.db = self.SessionLocal()
        self.device_id = f"test-diag-{uuid.uuid4().hex[:8]}"
        self.db.add(
            Device(
                id=self.device_id,
                device_name="Diag-Test-Node",
                hostname="diag-host",
                os_type="Windows",
                os_version="11",
            )
        )
        self.db.commit()

    def tearDown(self):
        self.db.rollback()
        self.db.close()

    def test_normal_laptop_telemetry_not_flagged_as_disk_bottleneck_or_score_5(self):
        """Verifies normal Windows telemetry (40.7% disk used, 71.6% RAM, 24.4% CPU) scores healthy."""
        metric = SystemMetric(
            device_id=self.device_id,
            timestamp=datetime.datetime.now(datetime.timezone.utc),
            cpu_percent=24.4,
            ram_percent=71.6,
            ram_used_mb=11450.0,
            ram_total_mb=16000.0,
            swap_percent=4.0,
            page_faults_per_sec=1.0,
            disk_percent=40.7,
            disk_read_mbs=0.05,
            disk_write_mbs=0.91,
            net_sent_kbs=10.0,
            net_recv_kbs=25.0,
            process_count=302,
            ctx_switches_per_sec=28000.0,
        )
        self.db.add(metric)
        self.db.commit()
        self.db.refresh(metric)

        diag = get_device_diagnostics(device_id=self.device_id, db=self.db)
        self.assertGreaterEqual(diag["health_score"], 85)
        self.assertFalse(diag["root_cause_analysis"]["is_anomaly"])
        self.assertEqual(diag["root_cause_analysis"]["category"], "NORMAL")
        self.assertEqual(diag["root_cause_analysis"]["probable_cause"], "Normal Operating Parameters")

        # Persisted prediction should be normalized 0.0 - 1.0
        pred = self.db.query(AIPrediction).filter(AIPrediction.metric_id == metric.id).one()
        self.assertLessEqual(pred.anomaly_score, 1.0)
        self.assertLessEqual(pred.degradation_risk, 1.0)

    def test_legacy_percentage_prediction_normalized_in_health_and_simulation(self):
        """Verifies legacy 0..100 values in ai_predictions don't break health score or simulation."""
        metric = SystemMetric(
            device_id=self.device_id,
            timestamp=datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(seconds=5),
            cpu_percent=20.0,
            ram_percent=68.0,
            ram_used_mb=10800.0,
            ram_total_mb=16000.0,
            swap_percent=3.0,
            page_faults_per_sec=10.0,
            disk_percent=41.0,
            disk_read_mbs=0.1,
            disk_write_mbs=0.5,
            net_sent_kbs=5.0,
            net_recv_kbs=15.0,
            process_count=300,
            ctx_switches_per_sec=20000.0,
        )
        self.db.add(metric)
        self.db.flush()
        # Legacy DB row storing 0..100 percentages
        self.db.add(
            AIPrediction(
                device_id=self.device_id,
                metric_id=metric.id,
                is_anomaly=False,
                anomaly_score=42.7,
                degradation_risk=21.8,
                probable_cause="Normal Operating Parameters",
                confidence=0.95,
            )
        )
        self.db.commit()

        score_res = get_device_health_score(device_id=self.device_id, db=self.db)
        self.assertGreaterEqual(score_res["report"]["overall_score"], 90)

        sim_res = simulate_self_recovery(
            device_id=self.device_id,
            payload=RecoverySimulateRequest(action_type="TRIM_MEMORY_WORKING_SETS"),
            db=self.db,
        )
        sim = sim_res["simulation"]
        self.assertLessEqual(sim["risk_before"], 1.0)
        self.assertLessEqual(sim["risk_after"], 1.0)

    def test_recovery_history_exposes_health_delta_and_trim_safe_action(self):
        """Verifies recovery history includes health_delta and working set trim has no Win32 handle error."""
        engine = SafeRecoveryEngine()
        exec_res = engine.execute_safe_action("TRIM_MEMORY_WORKING_SETS")
        self.assertTrue(exec_res["success"])
        for detail in exec_res.get("details", []):
            self.assertNotIn("0xc0000008", detail)

        hist_res = get_recovery_history(device_id=self.device_id, limit=10, db=self.db)
        self.assertEqual(hist_res["status"], "success")
        if hist_res["history"]:
            entry = hist_res["history"][0]
            self.assertIn("recovery_score_delta", entry)
            self.assertIn("health_delta", entry)
            self.assertEqual(entry["recovery_score_delta"], entry["health_delta"])

    def test_backend_logs_ring_buffer_and_routes(self):
        """Verifies structured logger writes to ring buffer and /logs routes return/filter entries."""
        clear_backend_logs()
        logger = get_logger("test_suite")
        logger.info("Test info log entry")
        logger.warning("Test warning log entry")
        logger.error("Test error log entry")

        all_logs = get_backend_logs(level=None, limit=50)
        self.assertEqual(all_logs["status"], "success")
        self.assertGreaterEqual(all_logs["summary"]["error_count"], 1)
        self.assertGreaterEqual(all_logs["summary"]["warning_count"], 1)

        err_logs = get_backend_logs(level="ERROR", limit=50)
        self.assertTrue(any("Test error log entry" in item["message"] for item in err_logs["logs"]))
        self.assertTrue(all(item["level"] == "ERROR" for item in err_logs["logs"]))

        cleared = clear_backend_logs()
        self.assertEqual(cleared["status"], "success")
        self.assertEqual(get_memory_log_handler().summary()["total"], 0)

    def test_end_to_end_ingest_diagnostics_and_recovery_audit_pipeline(self):
        """Verifies full backend flow: ingest -> latest -> diagnostics -> simulate -> execute -> audit log."""
        now_iso = datetime.datetime.now(datetime.timezone.utc).isoformat()
        payload = TelemetryIngestRequest(
            timestamp=now_iso,
            device_id=self.device_id,
            cpu=CPUMetricsSchema(
                cpu_percent=94.0,
                cpu_freq_mhz=3600.0,
                ctx_switches_per_sec=92000.0,
                interrupts_per_sec=4500.0,
                logical_cores=8,
            ),
            memory=MemoryMetricsSchema(
                ram_percent=74.0,
                ram_used_mb=11840.0,
                ram_total_mb=16000.0,
                swap_percent=2.0,
                page_faults_per_sec=500.0,
            ),
            disk=DiskMetricsSchema(
                disk_percent=42.0,
                disk_read_mbs=1.0,
                disk_write_mbs=2.0,
            ),
            network=NetworkMetricsSchema(
                net_sent_kbs=12.0,
                net_recv_kbs=45.0,
                tcp_connections_count=18,
            ),
            process=ProcessMetricsSchema(
                process_count=310,
                running_count=1,
                top_processes=[
                    ProcessItemSchema(
                        pid=9999,
                        name="stress_worker.exe",
                        cpu_percent=82.0,
                        memory_percent=5.0,
                        num_threads=4,
                        status="running",
                    )
                ],
            ),
            device_metadata=DeviceMetadataSchema(
                device_id=self.device_id,
                hostname="diag-host",
                os_type="Windows",
                os_version="11",
                architecture="AMD64",
                processor="x86_64",
            ),
        )

        ingest_res = ingest_telemetry(payload=payload, _token="dev", db=self.db)
        self.assertEqual(ingest_res.status, "success")

        devices_res = list_monitored_devices(limit=25, db=self.db)
        self.assertEqual(devices_res["status"], "success")
        self.assertTrue(any(d["device_id"] == self.device_id and d["is_live"] for d in devices_res["devices"]))

        latest = get_latest_metrics(device_id=self.device_id, db=self.db)
        self.assertEqual(latest.cpu.interrupts_per_sec, 4500.0)
        self.assertEqual(latest.network.tcp_connections_count, 18)

        hist = get_metrics_history(device_id=self.device_id, limit=10, db=self.db)
        self.assertEqual(len(hist), 1)

        diag = get_device_diagnostics(device_id=self.device_id, db=self.db)
        self.assertTrue(diag["root_cause_analysis"]["is_anomaly"])
        self.assertEqual(diag["root_cause_analysis"]["category"], "CPU")

        anom = get_device_anomalies(device_id=self.device_id, limit=10, db=self.db)
        self.assertGreaterEqual(anom["total_anomalies"], 1)

        sim = simulate_self_recovery(
            device_id=self.device_id,
            payload=RecoverySimulateRequest(action_type="THROTTLE_THREAD_PRIORITY"),
            db=self.db,
        )
        self.assertGreater(sim["simulation"]["health_delta"], 0)

        exec_res = execute_safe_recovery(
            device_id=self.device_id,
            payload=RecoveryExecuteRequest(action_type="THROTTLE_THREAD_PRIORITY", user_confirmed=True),
            db=self.db,
        )
        self.assertEqual(exec_res["status"], "success")

        audit = get_recovery_history(device_id=self.device_id, limit=10, db=self.db)
        self.assertEqual(audit["count"], 2)
        self.assertIn("health_delta", audit["history"][0])
        self.assertGreater(audit["history"][0]["health_delta"], 0)

    def test_all_recovery_playbook_actions_simulate_and_execute(self):
        """Verifies all 6 playbook action types simulate and execute safely with guardrails."""
        import os

        engine = SafeRecoveryEngine()
        stressed = {
            "cpu_percent": 92.0,
            "ram_percent": 94.0,
            "disk_percent": 45.0,
            "disk_write_mbs": 95.0,
            "disk_read_mbs": 35.0,
            "process_count": 365.0,
            "ctx_switches_per_sec": 85000.0,
            "page_faults_per_sec": 20000.0,
            "swap_percent": 14.0,
        }

        for action in [
            "TRIM_MEMORY_WORKING_SETS",
            "OPTIMIZE_PAGING_CONFIG",
            "THROTTLE_THREAD_PRIORITY",
            "DEFER_DISK_FLUSH_BUFFERS",
            "CLEAN_ORPHANED_WORKERS",
        ]:
            sim = engine.simulate_recovery(stressed, action_type=action, current_risk=0.85)
            self.assertGreater(sim.health_delta, 0, f"{action} should yield positive health delta")
            self.assertLess(sim.risk_after, sim.risk_before)

            exec_res = engine.execute_safe_action(action_type=action, user_confirmed=True)
            self.assertTrue(exec_res["success"], f"{action} execute failed: {exec_res}")

        obs = engine.simulate_recovery(stressed, action_type="MAINTAIN_OBSERVABILITY", current_risk=0.10)
        self.assertEqual(obs.health_delta, 0)

        # Critical OS process blacklist protection for both kill and priority throttle
        my_pid = os.getpid()
        blocked_throttle = engine.execute_safe_action(
            action_type="THROTTLE_THREAD_PRIORITY",
            target_pid=my_pid,
            user_confirmed=True,
        )
        self.assertFalse(blocked_throttle["success"])
        self.assertIn("Refusing to throttle", blocked_throttle["error"])

    def test_stress_lab_manager_lifecycle(self):
        """Verifies StressLabManager triggers CPU/BURST workloads, reports active status, and aborts."""
        lab = StressLabManager()
        with self.assertRaises(ValueError):
            lab.trigger("INVALID_TYPE", 3.0)

        idle = lab.get_status()
        self.assertFalse(idle["is_active"])

        started = lab.trigger("CPU", duration_seconds=3.0)
        self.assertEqual(started["status"], "started")
        self.assertEqual(started["test_type"], "CPU")

        active = lab.get_status()
        self.assertTrue(active["is_active"])
        self.assertGreater(active["remaining_seconds"], 0.0)

        stopped = lab.stop()
        self.assertEqual(stopped["status"], "stopped")
        self.assertFalse(lab.get_status()["is_active"])


if __name__ == "__main__":
    unittest.main()
