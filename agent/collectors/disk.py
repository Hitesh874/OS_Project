"""
AI-OS Doctor - Disk Telemetry Collector
Gathers primary storage utilization, partition health, and real-time read/write I/O throughput.
"""

import time
import os
from typing import Dict, Any
import psutil


class DiskCollector:
    """Instruments storage capacity and block I/O throughput rates."""

    def __init__(self, target_path: str = None):
        # Default to root partition (e.g. C:\ on Windows or / on Linux)
        self.target_path = target_path or os.path.abspath(os.sep)
        self._last_io = psutil.disk_io_counters() if hasattr(psutil, "disk_io_counters") else None
        self._last_time = time.time()

    def collect(self) -> Dict[str, Any]:
        """
        Samples storage partition metrics and calculates instantaneous read/write throughput (MB/s).
        """
        now = time.time()
        delta_time = max(now - self._last_time, 0.001)

        # 1. Storage Capacity
        usage = psutil.disk_usage(self.target_path)
        disk_total_gb = round(usage.total / (1024 ** 3), 2)
        disk_used_gb = round(usage.used / (1024 ** 3), 2)
        disk_free_gb = round(usage.free / (1024 ** 3), 2)
        disk_percent = float(usage.percent)

        # 2. Block I/O Throughput & IOPS
        current_io = psutil.disk_io_counters() if hasattr(psutil, "disk_io_counters") else None
        disk_read_mbs = 0.0
        disk_write_mbs = 0.0
        read_iops = 0.0
        write_iops = 0.0

        if current_io and self._last_io:
            read_bytes_delta = current_io.read_bytes - self._last_io.read_bytes
            write_bytes_delta = current_io.write_bytes - self._last_io.write_bytes
            reads_count_delta = current_io.read_count - self._last_io.read_count
            writes_count_delta = current_io.write_count - self._last_io.write_count

            if read_bytes_delta >= 0:
                disk_read_mbs = round((read_bytes_delta / (1024 * 1024)) / delta_time, 2)
            if write_bytes_delta >= 0:
                disk_write_mbs = round((write_bytes_delta / (1024 * 1024)) / delta_time, 2)
            if reads_count_delta >= 0:
                read_iops = round(reads_count_delta / delta_time, 1)
            if writes_count_delta >= 0:
                write_iops = round(writes_count_delta / delta_time, 1)

        self._last_io = current_io
        self._last_time = now

        return {
            "disk_path": self.target_path,
            "disk_total_gb": disk_total_gb,
            "disk_used_gb": disk_used_gb,
            "disk_free_gb": disk_free_gb,
            "disk_percent": disk_percent,
            "disk_read_mbs": disk_read_mbs,
            "disk_write_mbs": disk_write_mbs,
            "disk_read_iops": read_iops,
            "disk_write_iops": write_iops,
        }

