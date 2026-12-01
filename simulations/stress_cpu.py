"""
AI-OS Doctor - CPU Stress Benchmark Worker
Generates controlled, multithreaded CPU load using matrix multiplication loops.
Includes a hardcoded safety watchdog to prevent system lockup.
"""

import argparse
import multiprocessing
import os
import signal
import sys
import time


def _cpu_worker(stop_time: float):
    """Worker process calculating continuous square matrix dot-products."""
    # Matrix dimension balanced for CPU cache churn
    size = 250
    # Create simple numeric matrix
    a = [[1.0001 for _ in range(size)] for _ in range(size)]
    b = [[1.0002 for _ in range(size)] for _ in range(size)]

    while time.time() < stop_time:
        # Compute row-column multiplication
        for i in range(size):
            if time.time() >= stop_time:
                break
            _ = sum(a[i][k] * b[k][i] for k in range(size))


def run_cpu_stress(duration: float = 12.0, workers: int = None) -> bool:
    """
    Executes a controlled CPU stress run across multiple cores.
    Enforces a strict maximum duration of 25.0 seconds.
    """
    safe_duration = min(max(duration, 1.0), 25.0)
    worker_count = workers or max(1, multiprocessing.cpu_count() - 1)

    print(f"[+] Starting CPU Stress Test: {worker_count} workers, duration: {safe_duration:.1f}s")
    stop_time = time.time() + safe_duration

    processes = []
    for _ in range(worker_count):
        p = multiprocessing.Process(target=_cpu_worker, args=(stop_time,))
        p.daemon = True
        processes.append(p)
        p.start()

    try:
        for p in processes:
            p.join(timeout=safe_duration + 2.0)
            if p.is_alive():
                p.terminate()
        print("[+] CPU Stress Test completed successfully. All workers terminated.")
        return True
    except KeyboardInterrupt:
        print("\n[!] CPU Stress interrupted. Terminating workers...")
        for p in processes:
            p.terminate()
        return False


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="AI-OS Doctor CPU Stress Worker")
    parser.add_argument("--duration", "-d", type=float, default=12.0, help="Duration in seconds (max 25s)")
    parser.add_argument("--workers", "-w", type=int, default=None, help="Number of worker processes")
    args = parser.parse_args()

    run_cpu_stress(args.duration, args.workers)

