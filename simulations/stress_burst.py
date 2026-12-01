"""
AI-OS Doctor - Process Proliferation & Burst Benchmark Worker
Spawns a controlled cluster of lightweight worker subprocesses to test process table scalability.
Guarantees clean child process termination.
"""

import argparse
import subprocess
import sys
import time


def run_burst_stress(process_count: int = 15, duration: float = 8.0) -> bool:
    """
    Spawns process_count lightweight sleep workers simultaneously and waits for them.
    Safety cap: maximum 25 child processes.
    """
    safe_count = min(max(process_count, 2), 25)
    safe_duration = min(max(duration, 2.0), 15.0)

    print(f"[+] Starting Process Burst Test: Spawning {safe_count} workers for {safe_duration:.1f}s")
    procs = []

    # Command: run python snippet with identifiable marker for safe cleanup
    cmd = [sys.executable, "-c", f"import time; time.sleep({safe_duration})  # stress_burst_worker"]

    try:
        for _ in range(safe_count):
            p = subprocess.Popen(cmd)
            procs.append(p)

        print(f"[+] Successfully spawned {len(procs)} concurrent processes. Monitoring task queue...")
        for p in procs:
            p.wait(timeout=safe_duration + 3.0)

        print("[+] Process Burst completed. All child workers exited cleanly.")
        return True

    except (KeyboardInterrupt, subprocess.TimeoutExpired):
        print("\n[!] Process burst interrupted. Terminating child workers...")
        for p in procs:
            try:
                p.terminate()
            except Exception:
                pass
        return False


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="AI-OS Doctor Process Burst Worker")
    parser.add_argument("--count", "-c", type=int, default=15, help="Number of processes (default 15)")
    parser.add_argument("--duration", "-d", type=float, default=8.0, help="Duration in seconds (default 8s)")
    args = parser.parse_args()

    run_burst_stress(args.count, args.duration)

