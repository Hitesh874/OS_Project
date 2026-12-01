"""
AI-OS Doctor - Network Telemetry Collector
Gathers bandwidth throughput (KB/s), packet rates, and socket connection densities.
Does not log IP addresses or connection endpoints to uphold privacy-by-design.
"""

import time
from typing import Dict, Any
import psutil


class NetworkCollector:
    """Instruments network I/O throughput and socket state dynamics."""

    def __init__(self):
        self._last_io = psutil.net_io_counters() if hasattr(psutil, "net_io_counters") else None
        self._last_time = time.time()

    def collect(self) -> Dict[str, Any]:
        """
        Samples network adapters, computes bandwidth throughput in KB/s,
        and enumerates active TCP connection counts without recording sensitive IP endpoints.
        """
        now = time.time()
        delta_time = max(now - self._last_time, 0.001)

        current_io = psutil.net_io_counters() if hasattr(psutil, "net_io_counters") else None
        net_sent_kbs = 0.0
        net_recv_kbs = 0.0
        packets_sent_rate = 0.0
        packets_recv_rate = 0.0

        if current_io and self._last_io:
            sent_bytes_delta = current_io.bytes_sent - self._last_io.bytes_sent
            recv_bytes_delta = current_io.bytes_recv - self._last_io.bytes_recv
            sent_pkts_delta = current_io.packets_sent - self._last_io.packets_sent
            recv_pkts_delta = current_io.packets_recv - self._last_io.packets_recv

            if sent_bytes_delta >= 0:
                net_sent_kbs = round((sent_bytes_delta / 1024.0) / delta_time, 2)
            if recv_bytes_delta >= 0:
                net_recv_kbs = round((recv_bytes_delta / 1024.0) / delta_time, 2)
            if sent_pkts_delta >= 0:
                packets_sent_rate = round(sent_pkts_delta / delta_time, 1)
            if recv_pkts_delta >= 0:
                packets_recv_rate = round(recv_pkts_delta / delta_time, 1)

        # Count active connections without storing IP addresses
        tcp_connections_count = 0
        try:
            # psutil.net_connections may require privileges on some OS environments
            connections = psutil.net_connections(kind="tcp")
            tcp_connections_count = len(connections)
        except (psutil.AccessDenied, PermissionError, OSError, RuntimeError):
            tcp_connections_count = 0

        self._last_io = current_io
        self._last_time = now

        return {
            "net_sent_kbs": net_sent_kbs,
            "net_recv_kbs": net_recv_kbs,
            "packets_sent_per_sec": packets_sent_rate,
            "packets_recv_per_sec": packets_recv_rate,
            "tcp_connections_count": tcp_connections_count,
        }

