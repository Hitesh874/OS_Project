"""
AI-OS Doctor - Deterministic OS Health Scoring Service
Calculates transparent hardware stability indices, AI degradation penalties,
and health grades (0-100) with complete itemized deduction audit trails.
"""

from dataclasses import dataclass, field
from typing import Dict, List, Any


@dataclass
class HealthReport:
    """Detailed health report with transparent scoring formulas."""
    overall_score: int                     # 0 - 100
    grade: str                             # A, B, C, D, F
    status_label: str                      # OPTIMAL, STABLE, DEGRADED, CRITICAL, FAILING
    cpu_stability: int                     # 0 - 100
    ram_stability: int                     # 0 - 100
    disk_stability: int                    # 0 - 100
    process_stability: int                 # 0 - 100
    itemized_penalties: List[Dict[str, Any]]
    explanation: str

    def to_dict(self) -> Dict[str, Any]:
        return {
            "overall_score": self.overall_score,
            "grade": self.grade,
            "status_label": self.status_label,
            "subsystem_stability": {
                "cpu": self.cpu_stability,
                "ram": self.ram_stability,
                "disk": self.disk_stability,
                "process": self.process_stability,
            },
            "itemized_penalties": self.itemized_penalties,
            "explanation": self.explanation,
        }


class OSHealthService:
    """
    Transparent Operating System Health Calculator.
    Enforces clear mathematical scoring without opaque magic numbers.
    """

    @staticmethod
    def calculate_health(
        telemetry: Dict[str, float],
        is_anomaly: bool = False,
        anomaly_score: float = 0.0,
        degradation_risk: float = 0.0,
    ) -> HealthReport:
        """Computes comprehensive health score from instantaneous metrics and ML risk scores."""
        cpu = float(telemetry.get("cpu_percent", 0.0))
        ram = float(telemetry.get("ram_percent", 0.0))
        disk = float(telemetry.get("disk_percent", 0.0))
        disk_w = float(telemetry.get("disk_write_mbs", 0.0))
        disk_r = float(telemetry.get("disk_read_mbs", 0.0))
        proc_count = float(telemetry.get("process_count", 325.0))

        # Normalize 0..100 percentage inputs to 0.0..1.0 probabilities
        if anomaly_score > 1.0:
            anomaly_score = anomaly_score / 100.0
        anomaly_score = max(0.0, min(1.0, float(anomaly_score)))

        if degradation_risk > 1.0:
            degradation_risk = degradation_risk / 100.0
        degradation_risk = max(0.0, min(1.0, float(degradation_risk)))

        penalties: List[Dict[str, Any]] = []

        # 1. CPU Stability (Threshold: 25% nominal baseline)
        if cpu <= 25.0:
            cpu_stab = 100.0
        else:
            cpu_deduction = (cpu - 25.0) * 1.25
            cpu_stab = max(0.0, 100.0 - cpu_deduction)
            penalties.append({
                "subsystem": "CPU",
                "reason": f"CPU usage ({cpu:.1f}%) exceeds 25.0% nominal baseline threshold",
                "deduction": round(cpu_deduction * 0.35, 1),
            })

        # 2. Memory Stability (Threshold: 75% baseline)
        if ram <= 75.0:
            ram_stab = 100.0
        else:
            ram_deduction = (ram - 75.0) * 3.5
            ram_stab = max(0.0, 100.0 - ram_deduction)
            penalties.append({
                "subsystem": "Memory",
                "reason": f"RAM residency ({ram:.1f}%) exceeds 75.0% safe threshold",
                "deduction": round(ram_deduction * 0.35, 1),
            })

        # 3. Disk Stability (Threshold: 75% storage, 25 MB/s throughput)
        disk_deduction = 0.0
        if disk > 75.0:
            d_pen = (disk - 75.0) * 2.0
            disk_deduction += d_pen
            penalties.append({
                "subsystem": "Disk",
                "reason": f"Disk partition utilization ({disk:.1f}%) exceeds 75% capacity",
                "deduction": round(d_pen * 0.15, 1),
            })
        if (disk_w + disk_r) > 25.0:
            io_pen = min(50.0, (disk_w + disk_r - 25.0) * 0.8)
            disk_deduction += io_pen
            penalties.append({
                "subsystem": "Disk I/O",
                "reason": f"High storage I/O rate ({disk_w + disk_r:.1f} MB/s) causes queue contention",
                "deduction": round(io_pen * 0.15, 1),
            })
        disk_stab = max(0.0, 100.0 - disk_deduction)

        # 4. Process Stability (Baseline: 335 processes)
        if proc_count <= 335.0:
            proc_stab = 100.0
        else:
            proc_pen = min(70.0, (proc_count - 335.0) * 3.0)
            proc_stab = max(0.0, 100.0 - proc_pen)
            penalties.append({
                "subsystem": "Process",
                "reason": f"Elevated process count ({int(proc_count)}) increases OS scheduling overhead",
                "deduction": round(proc_pen * 0.15, 1),
            })

        # Weighted hardware composite
        composite_health = (
            0.35 * cpu_stab
            + 0.35 * ram_stab
            + 0.15 * disk_stab
            + 0.15 * proc_stab
        )

        # 5. AI Risk Penalties
        if is_anomaly and anomaly_score > 0.4:
            anom_pen = 15.0 * anomaly_score
            composite_health -= anom_pen
            penalties.append({
                "subsystem": "AI Anomaly",
                "reason": f"Isolation Forest flagged statistical outlier (score: {anomaly_score:.2f})",
                "deduction": round(anom_pen, 1),
            })

        if degradation_risk > 0.40:
            deg_pen = 20.0 * degradation_risk
            composite_health -= deg_pen
            penalties.append({
                "subsystem": "AI Degradation",
                "reason": f"Random Forest forecasts high failure/degradation probability ({degradation_risk * 100:.1f}%)",
                "deduction": round(deg_pen, 1),
            })

        final_score = int(max(5, min(100, round(composite_health))))

        # Grading scale
        if final_score >= 90:
            grade = "A"
            status = "OPTIMAL"
            explanation = "All core hardware subsystems operating well within nominal margins."
        elif final_score >= 75:
            grade = "B"
            status = "STABLE"
            explanation = "Operating system stable with moderate background resource utilization."
        elif final_score >= 60:
            grade = "C"
            status = "DEGRADED"
            explanation = "Noticeable resource strain. Some subsystems operating near saturation thresholds."
        elif final_score >= 40:
            grade = "D"
            status = "CRITICAL"
            explanation = "Heavy resource saturation. Degradation risk is elevated and responsiveness may degrade."
        else:
            grade = "F"
            status = "FAILING"
            explanation = "Severe hardware bottleneck or runaway workload detected. System requires recovery."

        return HealthReport(
            overall_score=final_score,
            grade=grade,
            status_label=status,
            cpu_stability=int(round(cpu_stab)),
            ram_stability=int(round(ram_stab)),
            disk_stability=int(round(disk_stab)),
            process_stability=int(round(proc_stab)),
            itemized_penalties=penalties,
            explanation=explanation,
        )

