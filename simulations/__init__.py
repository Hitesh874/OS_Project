"""
AI-OS Doctor - Simulations & OS Stress Lab Package
Exports controlled hardware stress benchmarks.
"""

from .stress_cpu import run_cpu_stress
from .stress_memory import run_memory_stress
from .stress_disk import run_disk_stress
from .stress_burst import run_burst_stress

__all__ = [
    "run_cpu_stress",
    "run_memory_stress",
    "run_disk_stress",
    "run_burst_stress",
]

