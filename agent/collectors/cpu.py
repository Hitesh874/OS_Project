"""
AI-OS Doctor - CPU Telemetry Collector
Gathers CPU utilization, clock frequency, core distribution, load average, and context switch metrics.
"""

import time
import os
from typing import Dict, Any, List, Optional
import psutil


class CPUCollector:
    """Instruments CPU utilization and hardware counter dynamics."""

    def __init__(self):
        # Prime internal psutil timer to prevent 0.0 values on initial read
        psutil.cpu_percent(interval=None)
        psutil.cpu_percent(interval=None, percpu=True)
        
        self._last_stats = psutil.cpu_stats() if hasattr(psutil, "cpu_stats") else None
        self._last_time = time.time()
        self._physical_cores = psutil.cpu_count(logical=False) or 1
        self._logical_cores = psutil.cpu_count(logical=True) or 1

    def collect(self) -> Dict[str, Any]:
        """
        Samples the current CPU state and calculates dynamic rates.
        Returns a sanitized dictionary of CPU metrics.
        """
        now = time.time()
        delta_time = max(now - self._last_time, 0.001)

        # 1. CPU Utilization (Total & Per-Core)
        total_percent = float(psutil.cpu_percent(interval=None))
        per_core_percent = [float(p) for p in psutil.cpu_percent(interval=None, percpu=True)]

        # 2. CPU Frequency
        freq = psutil.cpu_freq()
        current_freq_mhz = round(float(freq.current), 1) if freq and freq.current else None
        min_freq_mhz = round(float(freq.min), 1) if freq and freq.min else None
        max_freq_mhz = round(float(freq.max), 1) if freq and freq.max else None

        # 3. System Load Averages (1m, 5m, 15m)
        load_avg: List[float] = [0.0, 0.0, 0.0]
        try:
            if hasattr(psutil, "getloadavg"):
                raw_load = psutil.getloadavg()
                load_avg = [round(float(x), 2) for x in raw_load]
        except (AttributeError, OSError, RuntimeError):
            # Fallback for OS environments where getloadavg or performance counters are restricted
            load_avg = [round(total_percent / 100.0 * self._logical_cores, 2), 0.0, 0.0]

        # 4. Context Switches & Interrupt Rates
        ctx_switches_rate = 0.0
        interrupts_rate = 0.0
        current_stats = psutil.cpu_stats() if hasattr(psutil, "cpu_stats") else None

        if current_stats and self._last_stats:
            ctx_delta = current_stats.ctx_switches - self._last_stats.ctx_switches
            interrupts_delta = current_stats.interrupts - self._last_stats.interrupts
            ctx_switches_rate = round(max(ctx_delta / delta_time, 0.0), 1)
            interrupts_rate = round(max(interrupts_delta / delta_time, 0.0), 1)

        self._last_stats = current_stats
        self._last_time = now

        return {
            "cpu_percent": total_percent,
            "cpu_percent_per_core": per_core_percent,
            "cpu_freq_mhz": current_freq_mhz,
            "cpu_freq_min_mhz": min_freq_mhz,
            "cpu_freq_max_mhz": max_freq_mhz,
            "physical_cores": self._physical_cores,
            "logical_cores": self._logical_cores,
            "load_avg_1m": load_avg[0] if len(load_avg) > 0 else 0.0,
            "load_avg_5m": load_avg[1] if len(load_avg) > 1 else 0.0,
            "load_avg_15m": load_avg[2] if len(load_avg) > 2 else 0.0,
            "ctx_switches_per_sec": ctx_switches_rate,
            "interrupts_per_sec": interrupts_rate,
        }

