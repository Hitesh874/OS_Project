"""
AI-OS Doctor - Disk I/O Thrashing Benchmark Worker
Performs sequential and unbuffered temporary file write/read loops to induce storage controller congestion.
Automatically cleans up all temporary data.
"""

import argparse
import os
import signal
import tempfile
import time


def run_disk_stress(duration: float = 10.0, total_mb: int = 150) -> bool:
    """
    Writes and flushes temporary files to stimulate active storage I/O and disk queues.
    Guarantees automatic cleanup upon completion.
    """
    safe_duration = min(max(duration, 1.0), 25.0)
    chunk_size = 4 * 1024 * 1024  # 4 MB blocks
    num_chunks = max(1, total_mb // 4)
    data_block = b"X" * chunk_size

    print(f"[+] Starting Disk I/O Stress Test: Target ~{total_mb}MB across {safe_duration:.1f}s")
    stop_time = time.time() + safe_duration
    aborted = False

    def _handle_stop(_signum, _frame):
        nonlocal aborted
        aborted = True

    signal.signal(signal.SIGTERM, _handle_stop)
    signal.signal(signal.SIGINT, _handle_stop)

    with tempfile.TemporaryDirectory() as temp_dir:
        file_path = os.path.join(temp_dir, "ai_os_disk_benchmark.tmp")
        try:
            while time.time() < stop_time and not aborted:
                # 1. Sequential Write Phase with forced fsync
                with open(file_path, "wb") as f:
                    for _ in range(num_chunks):
                        if time.time() >= stop_time or aborted:
                            break
                        f.write(data_block)
                        f.flush()
                        os.fsync(f.fileno())

                # 2. Sequential Read Phase
                if os.path.exists(file_path) and not aborted:
                    with open(file_path, "rb") as f:
                        while f.read(chunk_size):
                            if time.time() >= stop_time or aborted:
                                break

        except (OSError, KeyboardInterrupt):
            print("\n[!] Disk stress interrupted.")
        finally:
            print("[+] Disk I/O Stress completed. Temporary benchmark files unlinked.")

    return True


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="AI-OS Doctor Disk I/O Stress Worker")
    parser.add_argument("--duration", "-d", type=float, default=10.0, help="Duration in seconds (default 10s)")
    parser.add_argument("--mb", "-m", type=int, default=150, help="Data volume in MB (default 150MB)")
    args = parser.parse_args()

    run_disk_stress(args.duration, args.mb)

