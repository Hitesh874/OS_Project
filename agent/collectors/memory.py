"""
AI-OS Doctor - Memory Telemetry Collector
Gathers physical RAM, virtual swap/pagefile metrics, and page fault rates.
Optimized for high-frequency execution (<2ms sampling latency).
"""

import time
from typing import Dict, Any
import psutil


class MemoryCollector:
    """Instruments physical and virtual memory allocation and page metrics."""

    def __init__(self):
        self._last_time = time.time()
        self._last_faults = self._sample_page_faults()

    def _sample_page_faults(self) -> int:
        """
        Samples page faults via kernel counters or process memory info.
        Cross-platform safe (Windows & Linux compatible).
        """
        try:
            swap = psutil.swap_memory()
            if hasattr(swap, "sin") and hasattr(swap, "sout") and (swap.sin > 0 or swap.sout > 0):
                return swap.sin + swap.sout
            # Windows fallback: monitor agent host process page faults
            current_proc = psutil.Process()
            mem_info = current_proc.memory_info()
            return getattr(mem_info, "num_page_faults", 0)
        except Exception:
            return 0

    def collect(self) -> Dict[str, Any]:
        """
        Samples the current physical and virtual memory state.
        Converts all raw byte values into megabytes (MB) for standardized ingestion.
        """
        now = time.time()
        delta_time = max(now - self._last_time, 0.001)

        # 1. Physical RAM
        vm = psutil.virtual_memory()
        ram_total_mb = round(vm.total / (1024 * 1024), 2)
        ram_available_mb = round(vm.available / (1024 * 1024), 2)
        ram_used_mb = round(vm.used / (1024 * 1024), 2)
        ram_percent = float(vm.percent)

        # 2. Swap / Pagefile Memory
        try:
            swap = psutil.swap_memory()
            swap_total_mb = round(swap.total / (1024 * 1024), 2) if swap.total > 0 else 0.0
            swap_used_mb = round(swap.used / (1024 * 1024), 2) if swap.total > 0 else 0.0
            swap_free_mb = round(swap.free / (1024 * 1024), 2) if swap.total > 0 else 0.0
            swap_percent = float(swap.percent) if swap.total > 0 else 0.0
        except (OSError, RuntimeError):
            swap_total_mb = 0.0
            swap_used_mb = 0.0
            swap_free_mb = 0.0
            swap_percent = 0.0

        # 3. Dynamic Page Fault Rate (faults per second)
        current_faults = self._sample_page_faults()
        page_faults_rate = 0.0
        if current_faults >= self._last_faults:
            delta_faults = current_faults - self._last_faults
            page_faults_rate = round(delta_faults / delta_time, 1)

        self._last_faults = current_faults
        self._last_time = now

        return {
            "ram_total_mb": ram_total_mb,
            "ram_used_mb": ram_used_mb,
            "ram_available_mb": ram_available_mb,
            "ram_percent": ram_percent,
            "swap_total_mb": swap_total_mb,
            "swap_used_mb": swap_used_mb,
            "swap_free_mb": swap_free_mb,
            "swap_percent": swap_percent,
            "page_faults_per_sec": page_faults_rate,
        }
