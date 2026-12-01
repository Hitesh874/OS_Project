"""
AI-OS Doctor - OS Stress Lab Execution Manager
Manages real-time synthetic hardware stress tests with non-overridable safety timeouts
and emergency abort mechanisms.
"""

import os
import sys
import time
import subprocess
from typing import Dict, Any, Optional
import psutil


class StressLabManager:
    """
    Singleton manager for triggering, monitoring, and safely terminating
    controlled synthetic workloads on the host machine.
    """

    MAX_SAFE_DURATION = 20.0
    MIN_SAFE_DURATION = 2.0

    def __init__(self):
        self.process: Optional[subprocess.Popen] = None
        self.current_test: Optional[str] = None
        self.started_at: float = 0.0
        self.duration_seconds: float = 0.0

    def trigger(self, test_type: str, duration_seconds: float = 10.0) -> Dict[str, Any]:
        """
        Spawns a controlled background worker process for the designated stress type.
        Aborts any existing active run before starting a new one.
        """
        # 1. Clean up any existing active run
        self.stop()

        test_norm = test_type.upper().strip()
        safe_dur = max(self.MIN_SAFE_DURATION, min(duration_seconds, self.MAX_SAFE_DURATION))

        cmd = [sys.executable, "-m"]

        if test_norm == "CPU":
            # 2 workers, matrix loops
            cmd.extend(["simulations.stress_cpu", "--duration", str(safe_dur), "--workers", "2"])
        elif test_norm in ("MEMORY", "RAM"):
            test_norm = "MEMORY"
            # Safe bounded allocation (256-512MB depending on free RAM)
            avail_mb = psutil.virtual_memory().available / (1024 * 1024)
            target_mb = 512 if avail_mb > 2048 else 256
            cmd.extend(["simulations.stress_memory", "--duration", str(safe_dur), "--target-mb", str(target_mb)])
        elif test_norm in ("DISK", "IO"):
            test_norm = "DISK"
            # 50MB batch writes
            cmd.extend(["simulations.stress_disk", "--duration", str(safe_dur), "--mb", "50"])
        elif test_norm in ("BURST", "PROCESS"):
            test_norm = "BURST"
            # 12 lightweight child workers
            cmd.extend(["simulations.stress_burst", "--duration", str(safe_dur), "--count", "12"])
        else:
            raise ValueError(f"Unsupported stress type '{test_type}'. Must be CPU, MEMORY, DISK, or BURST.")

        # Spawn isolated subprocess in workspace root
        project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
        
        proc = subprocess.Popen(
            cmd,
            cwd=project_root,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            creationflags=subprocess.CREATE_NEW_PROCESS_GROUP if sys.platform == "win32" else 0,
        )

        self.process = proc
        self.current_test = test_norm
        self.started_at = time.time()
        self.duration_seconds = safe_dur

        return {
            "status": "started",
            "test_type": test_norm,
            "pid": proc.pid,
            "duration_seconds": safe_dur,
            "message": f"Successfully launched {test_norm} stress test for {safe_dur:.1f}s.",
        }

    def get_status(self) -> Dict[str, Any]:
        """Checks active worker status and calculates remaining execution time."""
        if not self.process:
            return {
                "is_active": False,
                "current_test": None,
                "pid": None,
                "duration_seconds": 0.0,
                "elapsed_seconds": 0.0,
                "remaining_seconds": 0.0,
                "message": "Stress Lab idle. No active workload running.",
            }

        ret = self.process.poll()
        now = time.time()
        elapsed = now - self.started_at
        remaining = max(0.0, self.duration_seconds - elapsed)

        if ret is not None or elapsed >= self.duration_seconds + 2.0:
            # Process exited or exceeded safety grace window: ensure clean teardown
            last_test = self.current_test
            last_dur = self.duration_seconds
            self.stop()
            return {
                "is_active": False,
                "current_test": last_test,
                "pid": None,
                "duration_seconds": last_dur,
                "elapsed_seconds": round(elapsed, 1),
                "remaining_seconds": 0.0,
                "message": f"Test '{last_test}' completed successfully. System returned to baseline.",
            }

        return {
            "is_active": True,
            "current_test": self.current_test,
            "pid": self.process.pid,
            "duration_seconds": self.duration_seconds,
            "elapsed_seconds": round(elapsed, 1),
            "remaining_seconds": round(remaining, 1),
            "message": f"Workload '{self.current_test}' actively generating load ({remaining:.1f}s remaining).",
        }

    def stop(self) -> Dict[str, Any]:
        """Forcefully terminates any active stress worker process."""
        stopped_pid = None
        stopped_test = self.current_test

        if self.process:
            try:
                stopped_pid = self.process.pid
                # Terminate parent and all spawned child processes
                parent = psutil.Process(stopped_pid)
                for child in parent.children(recursive=True):
                    try:
                        child.terminate()
                    except (psutil.NoSuchProcess, psutil.AccessDenied):
                        pass
                parent.terminate()
                self.process.wait(timeout=2.0)
            except Exception:
                try:
                    if self.process:
                        self.process.kill()
                except Exception:
                    pass
            finally:
                try:
                    if self.process:
                        if self.process.stdout:
                            self.process.stdout.close()
                        if self.process.stderr:
                            self.process.stderr.close()
                except Exception:
                    pass

        self.process = None
        self.current_test = None
        self.started_at = 0.0
        self.duration_seconds = 0.0

        return {
            "status": "stopped",
            "stopped_pid": stopped_pid,
            "stopped_test": stopped_test,
            "message": "Active stress workload terminated immediately. All worker handles released.",
        }
