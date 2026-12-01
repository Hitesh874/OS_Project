"""
AI-OS Doctor - Controlled Benchmark Dataset Collector
Generates and labels an empirical OS hardware telemetry dataset across multiple system states:
NORMAL, CPU_STRESS, MEMORY_STRESS, DISK_STRESS, and PROCESS_BURST.
Adheres strictly to scientific repeatability (no fabricated or randomized numbers).
"""

import argparse
import csv
import datetime
import os
import sys
import threading
import time
from pathlib import Path

# Add project root to sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from agent.agent import OSMonitoringAgent
from agent.config import AgentConfig
from simulations.stress_cpu import run_cpu_stress
from simulations.stress_memory import run_memory_stress
from simulations.stress_disk import run_disk_stress
from simulations.stress_burst import run_burst_stress

RAW_DATASET_PATH = PROJECT_ROOT / "ml" / "data" / "raw" / "benchmark_dataset.csv"

FIELDNAMES = [
    "timestamp",
    "cpu_percent",
    "cpu_freq_mhz",
    "ctx_switches_per_sec",
    "interrupts_per_sec",
    "ram_percent",
    "ram_used_mb",
    "ram_total_mb",
    "swap_percent",
    "page_faults_per_sec",
    "disk_percent",
    "disk_read_mbs",
    "disk_write_mbs",
    "net_sent_kbs",
    "net_recv_kbs",
    "process_count",
    "workload_type",
    "is_anomaly",
    "degradation_risk",
    "probable_cause",
]


class BenchmarkDataCollector:
    """Orchestrates controlled workload phases and streams real empirical telemetry into a CSV dataset."""

    def __init__(self, output_path: Path = RAW_DATASET_PATH):
        self.output_path = output_path
        self.output_path.parent.mkdir(parents=True, exist_ok=True)
        self.agent = OSMonitoringAgent(AgentConfig())
        self.total_collected = 0

    def _sample_and_record(
        self,
        writer,
        csv_file,
        workload_type: str,
        is_anomaly: int,
        degradation_risk: float,
        probable_cause: str,
        samples_count: int,
        interval: float = 1.0,
    ):
        """Samples live telemetry from hardware and commits rows to CSV."""
        for i in range(samples_count):
            payload = self.agent.sample_all()
            cpu = payload["cpu"]
            mem = payload["memory"]
            disk = payload["disk"]
            proc = payload["process"]
            net = payload["network"]

            row = {
                "timestamp": payload["timestamp"],
                "cpu_percent": cpu["cpu_percent"],
                "cpu_freq_mhz": cpu["cpu_freq_mhz"] or 0.0,
                "ctx_switches_per_sec": cpu["ctx_switches_per_sec"],
                "interrupts_per_sec": cpu["interrupts_per_sec"],
                "ram_percent": mem["ram_percent"],
                "ram_used_mb": mem["ram_used_mb"],
                "ram_total_mb": mem["ram_total_mb"],
                "swap_percent": mem["swap_percent"],
                "page_faults_per_sec": mem["page_faults_per_sec"],
                "disk_percent": disk["disk_percent"],
                "disk_read_mbs": disk["disk_read_mbs"],
                "disk_write_mbs": disk["disk_write_mbs"],
                "net_sent_kbs": net["net_sent_kbs"],
                "net_recv_kbs": net["net_recv_kbs"],
                "process_count": proc["process_count"],
                "workload_type": workload_type,
                "is_anomaly": is_anomaly,
                "degradation_risk": degradation_risk,
                "probable_cause": probable_cause,
            }

            writer.writerow(row)
            csv_file.flush()
            self.total_collected += 1

            status_msg = (
                f"[{self.total_collected:>4d}] State: {workload_type:<14} | "
                f"CPU: {cpu['cpu_percent']:>5.1f}% | RAM: {mem['ram_percent']:>5.1f}% | "
                f"Disk W: {disk['disk_write_mbs']:>5.1f} MB/s | Anomaly: {is_anomaly}"
            )
            print(status_msg)
            time.sleep(interval)

    def run_benchmark_collection(self, scale: float = 1.0):
        """
        Runs complete benchmark experiment sequence across all states.
        scale: factor adjusting sample count (1.0 = standard ~120 samples, 0.25 = fast ~30 samples)
        """
        print("=" * 80)
        print("  AI-OS DOCTOR: EMPIRICAL BENCHMARK DATASET GENERATION HARNESS")
        print("=" * 80)
        print(f"  Target File : {self.output_path}")
        print(f"  Scale Factor: {scale:.2f}")
        print("-" * 80)

        write_header = not self.output_path.is_file() or os.path.getsize(self.output_path) == 0

        with open(self.output_path, "a", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=FIELDNAMES)
            if write_header:
                writer.writeheader()

            # --- Phase 1: NORMAL BASELINE ---
            print("\n>>> Phase 1/5: Capturing Normal Operating Baseline...")
            self._sample_and_record(
                writer, f, "NORMAL", 0, 0.05, "Normal",
                samples_count=int(25 * scale), interval=1.0
            )

            # --- Phase 2: CPU STRESS WORKLOAD ---
            print("\n>>> Phase 2/5: Stimulating CPU Saturation Anomaly...")
            t_cpu = threading.Thread(target=run_cpu_stress, kwargs={"duration": 12.0 * scale})
            t_cpu.start()
            self._sample_and_record(
                writer, f, "CPU_STRESS", 1, 0.88, "CPU Saturation",
                samples_count=int(12 * scale), interval=1.0
            )
            t_cpu.join()

            # Normal Cooldown
            print("\n>>> Cooling down (Baseline Recovery)...")
            self._sample_and_record(
                writer, f, "NORMAL", 0, 0.05, "Normal",
                samples_count=int(8 * scale), interval=1.0
            )

            # --- Phase 3: MEMORY PRESSURE WORKLOAD ---
            print("\n>>> Phase 3/5: Stimulating Memory Pressure & Page Faults...")
            t_mem = threading.Thread(target=run_memory_stress, kwargs={"target_mb": 700, "duration": 10.0 * scale})
            t_mem.start()
            self._sample_and_record(
                writer, f, "MEMORY_STRESS", 1, 0.92, "Memory Pressure",
                samples_count=int(10 * scale), interval=1.0
            )
            t_mem.join()

            # Normal Cooldown
            print("\n>>> Cooling down (Baseline Recovery)...")
            self._sample_and_record(
                writer, f, "NORMAL", 0, 0.05, "Normal",
                samples_count=int(8 * scale), interval=1.0
            )

            # --- Phase 4: DISK I/O THRASHING WORKLOAD ---
            print("\n>>> Phase 4/5: Stimulating Disk I/O Bottleneck...")
            t_disk = threading.Thread(target=run_disk_stress, kwargs={"duration": 10.0 * scale, "total_mb": 120})
            t_disk.start()
            self._sample_and_record(
                writer, f, "DISK_STRESS", 1, 0.78, "Disk Bottleneck",
                samples_count=int(10 * scale), interval=1.0
            )
            t_disk.join()

            # Normal Cooldown
            print("\n>>> Cooling down (Baseline Recovery)...")
            self._sample_and_record(
                writer, f, "NORMAL", 0, 0.05, "Normal",
                samples_count=int(8 * scale), interval=1.0
            )

            # --- Phase 5: PROCESS BURST WORKLOAD ---
            print("\n>>> Phase 5/5: Stimulating Task Queue Proliferation...")
            t_burst = threading.Thread(target=run_burst_stress, kwargs={"process_count": 12, "duration": 8.0 * scale})
            t_burst.start()
            self._sample_and_record(
                writer, f, "PROCESS_BURST", 1, 0.72, "Process Proliferation",
                samples_count=int(8 * scale), interval=1.0
            )
            t_burst.join()

            # Final Normal Baseline
            print("\n>>> Finalizing Normal Baseline...")
            self._sample_and_record(
                writer, f, "NORMAL", 0, 0.05, "Normal",
                samples_count=int(10 * scale), interval=1.0
            )

        print("\n" + "=" * 80)
        print(f"[+] Empirical dataset generation complete! Total rows saved: {self.total_collected}")
        print(f"[+] Output file location: {self.output_path}")
        print("=" * 80)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="AI-OS Doctor Benchmark Telemetry Collector")
    parser.add_argument("--scale", "-s", type=float, default=1.0, help="Scale factor for run length (default: 1.0)")
    parser.add_argument("--fast", action="store_true", help="Quick run mode (~30 samples) for verification")
    args = parser.parse_args()

    scale_factor = 0.25 if args.fast else args.scale
    collector = BenchmarkDataCollector()
    collector.run_benchmark_collection(scale=scale_factor)

