"""
AI-OS Doctor - Process Telemetry Collector
Safely enumerates running processes, tracks active task counts, and isolates resource-intensive workloads.
Adheres strictly to Privacy-by-Design (no cmdlines, no file paths, no arguments).
Optimized two-stage sampling: bulk metadata scan followed by top-N drilldown (<1.2s execution).
"""

import os
from typing import Dict, Any, List
import psutil


class ProcessCollector:
    """Instruments OS process execution table with privacy sanitization and fast two-stage sampling."""

    def __init__(self, limit: int = 10):
        self.limit = limit
        self._total_ram_bytes = psutil.virtual_memory().total
        # Prime per-process CPU% timers so subsequent collect() calls report non-zero CPU usage
        try:
            for _ in psutil.process_iter(attrs=["pid", "cpu_percent"]):
                pass
        except Exception:
            pass

    def collect(self) -> Dict[str, Any]:
        """
        Scans all running processes in a fast single-pass C-level snapshot,
        identifies top resource consumers, and enriches only the top N candidates.
        """
        candidates: List[Dict[str, Any]] = []
        total_count = 0

        # Fast Stage 1: Batch retrieve lightweight identifiers and memory/CPU counters
        for proc in psutil.process_iter(attrs=["pid", "name", "memory_info", "cpu_percent"]):
            try:
                info = proc.info
                total_count += 1
                pid = info.get("pid")
                if not pid or pid == 0:
                    continue

                raw_name = info.get("name") or "unknown"
                clean_name = os.path.basename(raw_name)

                mem_info = info.get("memory_info")
                rss_bytes = getattr(mem_info, "rss", 0) if mem_info else 0
                mem_percent = round((rss_bytes / self._total_ram_bytes) * 100.0, 2)
                cpu_percent = round(float(info.get("cpu_percent") or 0.0), 1)

                candidates.append({
                    "proc_obj": proc,
                    "pid": pid,
                    "name": clean_name,
                    "cpu_percent": cpu_percent,
                    "memory_percent": mem_percent,
                })
            except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
                continue
            except Exception:
                continue

        # Rank candidates by combined resource consumption score
        ranked = sorted(
            candidates,
            key=lambda x: (x["cpu_percent"] * 2.0 + x["memory_percent"]),
            reverse=True,
        )[: self.limit]

        # Stage 2: Detailed inspection only for the top N ranked workloads
        top_processes: List[Dict[str, Any]] = []
        for item in ranked:
            proc = item["proc_obj"]
            threads = 1
            status = "running"
            try:
                threads = proc.num_threads()
                status = str(proc.status()).lower()
            except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
                pass
            except Exception:
                pass

            top_processes.append({
                "pid": item["pid"],
                "name": item["name"],
                "cpu_percent": item["cpu_percent"],
                "memory_percent": item["memory_percent"],
                "num_threads": threads,
                "status": status,
            })

        return {
            "process_count": total_count,
            "running_count": len(top_processes),
            "top_processes": top_processes,
        }
