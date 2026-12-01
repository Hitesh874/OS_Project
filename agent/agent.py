"""
AI-OS Doctor - Local OS Monitoring Agent Daemon
Samples hardware metrics, sanitizes data, prints live terminal status, and transmits telemetry.
"""

import argparse
import datetime
import os
import signal
import sys
import time
from typing import Dict, Any

from .config import AgentConfig
from .buffer import OfflineBuffer
from .api_client import TelemetryAPIClient
from .collectors import (
    CPUCollector,
    MemoryCollector,
    DiskCollector,
    ProcessCollector,
    NetworkCollector,
)


class OSMonitoringAgent:
    """Master agent coordinating hardware telemetry collectors and network transmission."""

    def __init__(self, config: AgentConfig = None):
        self.config = config or AgentConfig()
        self.buffer = OfflineBuffer(self.config.buffer_db_path, self.config.max_buffer_records)
        self.api_client = TelemetryAPIClient(self.config, self.buffer)

        # Initialize hardware instrumentation probes
        self.cpu_collector = CPUCollector()
        self.memory_collector = MemoryCollector()
        self.disk_collector = DiskCollector()
        self.process_collector = ProcessCollector(limit=10)
        self.network_collector = NetworkCollector()

        self._running = False

    def sample_all(self) -> Dict[str, Any]:
        """Collects telemetry from all hardware subsystems and formats an integrated payload."""
        now_utc = datetime.datetime.now(datetime.timezone.utc).isoformat()

        cpu_data = self.cpu_collector.collect()
        mem_data = self.memory_collector.collect()
        disk_data = self.disk_collector.collect()
        proc_data = self.process_collector.collect()
        net_data = self.network_collector.collect()

        payload = {
            "timestamp": now_utc,
            "device_id": self.config.device_id,
            "cpu": cpu_data,
            "memory": mem_data,
            "disk": disk_data,
            "process": proc_data,
            "network": net_data,
        }
        return payload

    def print_status_banner(self, payload: Dict[str, Any], transmit_msg: str):
        """Prints a clean, single-line telemetry status update in the terminal."""
        cpu_p = payload["cpu"]["cpu_percent"]
        mem_p = payload["memory"]["ram_percent"]
        mem_used = payload["memory"]["ram_used_mb"]
        disk_p = payload["disk"]["disk_percent"]
        procs = payload["process"]["process_count"]
        net_tx = payload["network"]["net_sent_kbs"]
        net_rx = payload["network"]["net_recv_kbs"]
        queue = self.buffer.count()

        timestamp_str = datetime.datetime.now().strftime("%H:%M:%S")

        status_line = (
            f"[{timestamp_str}] "
            f"CPU: {cpu_p:>5.1f}% | "
            f"RAM: {mem_p:>5.1f}% ({mem_used:>6.0f}MB) | "
            f"Disk: {disk_p:>5.1f}% | "
            f"Tasks: {procs:>3d} | "
            f"Net: ↑{net_tx:>5.1f} KB/s ↓{net_rx:>5.1f} KB/s | "
            f"Queue: {queue} | {transmit_msg}"
        )
        print(status_line)

    def run(self, once: bool = False, verbose: bool = False):
        """Executes the agent monitoring loop."""
        self._running = True
        device_meta = self.config.get_device_info()

        print("=" * 90)
        print("  AI-OS DOCTOR: LOCAL OPERATING SYSTEM MONITORING AGENT")
        print("=" * 90)
        print(f"  * Device ID   : {device_meta['device_id']}")
        print(f"  * Hostname    : {device_meta['hostname']} ({device_meta['os_type']} {device_meta['os_version']})")
        print(f"  * Backend URL : {self.config.backend_url}")
        print(f"  * Interval    : {self.config.interval}s")
        print(f"  * Spool Buffer: {self.config.buffer_db_path}")
        print("-" * 90)
        print("Starting live telemetry stream... (Press Ctrl+C to terminate cleanly)")
        print("-" * 90)

        # Allow initial probe counters to stabilize
        time.sleep(0.5)

        try:
            while self._running:
                loop_start = time.time()

                payload = self.sample_all()
                success, msg = self.api_client.send_telemetry(payload)

                if verbose:
                    import json
                    print(json.dumps(payload, indent=2))
                else:
                    self.print_status_banner(payload, msg)

                if once:
                    break

                # Sleep precision adjustment to maintain exact sampling frequency
                elapsed = time.time() - loop_start
                sleep_duration = max(self.config.interval - elapsed, 0.1)
                time.sleep(sleep_duration)

        except KeyboardInterrupt:
            print("\n[!] Gracefully shutting down AI-OS Doctor Agent daemon...")
        finally:
            self._running = False
            print("[+] Agent stopped. Spool buffer safely retained on disk.")


def parse_args():
    parser = argparse.ArgumentParser(description="AI-OS Doctor Local Monitoring Agent")
    parser.add_argument(
        "--once",
        "-1",
        action="store_true",
        help="Collect a single telemetry snapshot and exit immediately.",
    )
    parser.add_argument(
        "--verbose",
        "-v",
        action="store_true",
        help="Print detailed JSON telemetry payload to stdout.",
    )
    parser.add_argument(
        "--interval",
        "-i",
        type=float,
        default=None,
        help="Override sampling interval in seconds (default: 5.0s).",
    )
    return parser.parse_args()


def main():
    args = parse_args()
    config = AgentConfig()
    if args.interval:
        config.interval = max(args.interval, 0.5)

    agent = OSMonitoringAgent(config)

    def signal_handler(sig, frame):
        print("\nTermination signal received.")
        sys.exit(0)

    signal.signal(signal.SIGINT, signal_handler)
    agent.run(once=args.once, verbose=args.verbose)


if __name__ == "__main__":
    main()

