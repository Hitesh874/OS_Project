"""
AI-OS Doctor - Memory Pressure & Thrashing Benchmark Worker
Allocates controlled RAM buffers in 64MB steps to trigger working set expansion and page faults.
Strict safety limits prevent system out-of-memory (OOM) conditions.
"""

import argparse
import gc
import sys
import time
import psutil


def run_memory_stress(target_mb: int = 800, duration: float = 10.0) -> bool:
    """
    Allocates memory in controlled steps and holds for duration seconds.
    Aborts immediately if available system memory falls below 500 MB.
    """
    safe_duration = min(max(duration, 1.0), 25.0)
    print(f"[+] Starting Memory Pressure Test: Target ~{target_mb}MB, duration: {safe_duration:.1f}s")

    buffers = []
    chunk_size = 64 * 1024 * 1024  # 64 MB chunks
    chunks_needed = max(1, target_mb // 64)

    try:
        for i in range(chunks_needed):
            # Pre-flight safety check: Ensure host has at least 500 MB free RAM
            vm = psutil.virtual_memory()
            available_mb = vm.available / (1024 * 1024)
            if available_mb < 500.0:
                print(f"[!] Safety threshold reached: only {available_mb:.0f}MB available. Stopping allocation.")
                break

            # Allocate and dirty the pages to force real OS page commitment
            buf = bytearray(chunk_size)
            # Write every 4KB (page boundary) to trigger page faults
            for offset in range(0, chunk_size, 4096):
                buf[offset] = 0xFF
            buffers.append(buf)

        total_allocated = len(buffers) * 64
        print(f"[+] Memory pressure active: {total_allocated}MB committed into working set. Holding for {safe_duration:.1f}s...")
        time.sleep(safe_duration)

    except (MemoryError, KeyboardInterrupt):
        print("\n[!] Memory allocation interrupted or capped. Releasing resources...")
    finally:
        # Explicit teardown and garbage collection
        buffers.clear()
        del buffers
        gc.collect()
        print("[+] Memory pressure released. Working set reclaimed by OS.")

    return True


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="AI-OS Doctor Memory Pressure Worker")
    parser.add_argument("--target-mb", "-m", type=int, default=800, help="Target allocation in MB (default 800MB)")
    parser.add_argument("--duration", "-d", type=float, default=10.0, help="Duration in seconds (default 10s)")
    args = parser.parse_args()

    run_memory_stress(args.target_mb, args.duration)

