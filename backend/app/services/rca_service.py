"""
AI-OS Doctor - Explainable Root-Cause Analysis (RCA Engine)
Identifies the dominant subsystem driving OS anomalies using multivariate Z-score deviations,
OS queueing theory weighting, and process attribution.
"""

import math
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Any


@dataclass
class BaselineProfile:
    """Statistical normal baseline distributions computed from empirical benchmarks."""
    means: Dict[str, float] = field(default_factory=lambda: {
        "cpu_percent": 26.5,
        "ram_percent": 82.8,
        "disk_percent": 3.5,
        "disk_write_mbs": 3.9,
        "disk_read_mbs": 1.8,
        "net_sent_kbs": 65.7,
        "net_recv_kbs": 666.5,
        "process_count": 327.6,
        "ctx_switches_per_sec": 38626.8,
        "page_faults_per_sec": 1033.7,
        "swap_percent": 4.4,
    })
    
    # Minimum standard deviations enforce numerical stability and avoid hypersensitivity
    stds: Dict[str, float] = field(default_factory=lambda: {
        "cpu_percent": 5.4,
        "ram_percent": 2.5,        # Clamped floor (empirical was 0.35, clamp to 2.5% for general OS stability)
        "disk_percent": 5.0,       # Clamped floor
        "disk_write_mbs": 6.1,
        "disk_read_mbs": 5.5,
        "net_sent_kbs": 80.0,
        "net_recv_kbs": 300.0,
        "process_count": 5.0,      # Clamped floor so +-2 processes isn't an anomaly
        "ctx_switches_per_sec": 15860.0,
        "page_faults_per_sec": 1545.0,
        "swap_percent": 2.0,
    })


@dataclass
class ContributingFactor:
    """Quantified metric deviation contributing to system stress or anomaly."""
    metric: str
    label: str
    current_value: float
    unit: str
    baseline_mean: float
    z_score: float
    severity: str  # NORMAL, MODERATE, ELEVATED, CRITICAL
    explanation: str


@dataclass
class RCADiagnosis:
    """Comprehensive explainable root cause analysis result."""
    probable_cause: str
    category: str  # CPU, MEMORY, DISK, PROCESS, NETWORK, NORMAL
    confidence: float
    is_anomaly: bool
    dominant_metric: str
    max_z_score: float
    subsystem_scores: Dict[str, float]
    contributing_factors: List[Dict[str, Any]]
    suspect_processes: List[Dict[str, Any]]
    clinical_summary: str
    recommended_action_hints: List[str]

    def to_dict(self) -> Dict[str, Any]:
        return {
            "probable_cause": self.probable_cause,
            "category": self.category,
            "confidence": round(self.confidence, 4),
            "is_anomaly": self.is_anomaly,
            "dominant_metric": self.dominant_metric,
            "max_z_score": round(self.max_z_score, 2),
            "subsystem_scores": {k: round(v, 2) for k, v in self.subsystem_scores.items()},
            "contributing_factors": self.contributing_factors,
            "suspect_processes": self.suspect_processes,
            "clinical_summary": self.clinical_summary,
            "recommended_action_hints": self.recommended_action_hints,
        }


class RootCauseAnalysisEngine:
    """
    Multivariate Root-Cause Attribution Engine.
    Analyzes telemetry vectors against empirical baselines using statistical deviations
    and domain-informed OS heuristic bounds.
    """

    METRIC_LABELS = {
        "cpu_percent": ("CPU Utilization", "%"),
        "ram_percent": ("RAM Utilization", "%"),
        "disk_percent": ("Disk Storage Utilization", "%"),
        "disk_write_mbs": ("Disk Write Throughput", "MB/s"),
        "disk_read_mbs": ("Disk Read Throughput", "MB/s"),
        "net_sent_kbs": ("Network Outbound Traffic", "KB/s"),
        "net_recv_kbs": ("Network Inbound Traffic", "KB/s"),
        "process_count": ("Active Process Count", "tasks"),
        "ctx_switches_per_sec": ("Context Switch Rate", "/s"),
        "page_faults_per_sec": ("Virtual Memory Page Faults", "/s"),
        "swap_percent": ("Swap File Usage", "%"),
    }

    def __init__(self, baseline: Optional[BaselineProfile] = None):
        self.baseline = baseline or BaselineProfile()

    def compute_z_scores(self, telemetry: Dict[str, float]) -> Dict[str, float]:
        """Calculates normalized Z-score deviations for all observable telemetry metrics."""
        z_scores = {}
        for metric, mean_val in self.baseline.means.items():
            if metric in telemetry:
                std_val = self.baseline.stds.get(metric, 1.0)
                std_val = max(0.001, std_val)
                raw_val = float(telemetry[metric])
                z_scores[metric] = (raw_val - mean_val) / std_val
        return z_scores

    def diagnose(
        self,
        telemetry: Dict[str, float],
        top_processes: Optional[List[Dict[str, Any]]] = None,
        is_ml_anomaly: bool = False,
        degradation_risk: float = 0.0,
    ) -> RCADiagnosis:
        """
        Executes multivariate root-cause analysis on the telemetry snapshot.
        Correlates hardware deviations with culprit process snapshots.
        """
        # Normalize 0..100 percentage inputs to 0.0..1.0 probability
        if degradation_risk > 1.0:
            degradation_risk = degradation_risk / 100.0
        degradation_risk = max(0.0, min(1.0, float(degradation_risk)))

        z_scores = self.compute_z_scores(telemetry)

        # 1. Compute positive deviations (clamped at 0 for resource saturation)
        z_pos = {k: max(0.0, v) for k, v in z_scores.items()}

        # 2. Subsystem Queueing Impact Scores
        cpu_val = telemetry.get("cpu_percent", 0.0)
        ram_val = telemetry.get("ram_percent", 0.0)
        disk_pct_val = telemetry.get("disk_percent", 0.0)
        disk_w_val = telemetry.get("disk_write_mbs", 0.0)
        disk_r_val = telemetry.get("disk_read_mbs", 0.0)
        pf_val = telemetry.get("page_faults_per_sec", 0.0)
        proc_val = telemetry.get("process_count", 0.0)

        cpu_score = 1.0 * z_pos.get("cpu_percent", 0.0) + 0.35 * z_pos.get("ctx_switches_per_sec", 0.0)
        mem_score = (
            1.2 * z_pos.get("ram_percent", 0.0)
            + 0.7 * z_pos.get("page_faults_per_sec", 0.0)
            + 0.5 * z_pos.get("swap_percent", 0.0)
        )
        # disk_percent is storage capacity used (normal OS drives sit at 30-75%);
        # only penalize disk capacity in Disk I/O Bottleneck scoring when near exhaustion (>= 80%).
        disk_cap_z = max(0.0, (disk_pct_val - 80.0) / 5.0) if disk_pct_val >= 80.0 else 0.0
        disk_score = (
            0.9 * z_pos.get("disk_write_mbs", 0.0)
            + 0.7 * z_pos.get("disk_read_mbs", 0.0)
            + 0.4 * disk_cap_z
        )
        proc_score = 1.0 * z_pos.get("process_count", 0.0)
        net_score = 0.5 * z_pos.get("net_recv_kbs", 0.0) + 0.5 * z_pos.get("net_sent_kbs", 0.0)

        # 3. Domain Threshold Boosters (Queueing Saturation Overrides)

        if cpu_val >= 80.0:
            cpu_score += 3.5
        elif cpu_val >= 50.0:
            cpu_score += 1.5

        if ram_val >= 88.0:
            mem_score += 3.0
        if pf_val >= 8000.0:
            mem_score += 2.5

        if disk_w_val >= 40.0 or disk_r_val >= 40.0:
            disk_score += 4.0

        if proc_val >= self.baseline.means["process_count"] + 8:
            proc_score += 3.0

        subsystems = {
            "CPU": cpu_score,
            "MEMORY": mem_score,
            "DISK": disk_score,
            "PROCESS": proc_score,
            "NETWORK": net_score,
        }

        # 4. Check for dominant bottleneck
        dominant_subsystem = max(subsystems, key=subsystems.get)
        dominant_score = subsystems[dominant_subsystem]

        # Exclude static disk_percent from triggering false I/O anomalies unless >= 80%
        anomaly_z_scores = {
            k: v for k, v in z_scores.items()
            if k != "disk_percent" or disk_pct_val >= 80.0
        }
        max_z_metric = max(anomaly_z_scores, key=lambda k: anomaly_z_scores[k]) if anomaly_z_scores else "none"
        max_z_val = anomaly_z_scores.get(max_z_metric, 0.0)

        # Determine anomaly criteria:
        # Triggered if ML model signaled anomaly, or degradation risk > 50%, or statistical deviation is strong
        is_anomaly = bool(
            is_ml_anomaly
            or degradation_risk >= 0.50
            or dominant_score >= 2.0
            or max_z_val >= 2.5
            or cpu_val >= 75.0
            or ram_val >= 90.0
            or disk_w_val >= 50.0
        )

        # 5. Extract Contributing Factors
        factors: List[Dict[str, Any]] = []
        for metric, z in sorted(anomaly_z_scores.items(), key=lambda item: item[1], reverse=True):
            if z >= 1.5 or (metric == "cpu_percent" and cpu_val >= 50.0) or (metric == "ram_percent" and ram_val >= 85.0):
                label, unit = self.METRIC_LABELS.get(metric, (metric, ""))
                cur_v = telemetry.get(metric, 0.0)
                mean_v = self.baseline.means.get(metric, 0.0)

                if z >= 3.5 or cur_v >= 85.0:
                    severity = "CRITICAL"
                elif z >= 2.2:
                    severity = "ELEVATED"
                else:
                    severity = "MODERATE"

                explanation = (
                    f"{label} ({cur_v}{unit}) is {abs(z):.1f} std deviations above baseline normal ({mean_v:.1f}{unit})."
                )
                factors.append({
                    "metric": metric,
                    "label": label,
                    "current_value": round(cur_v, 2),
                    "unit": unit,
                    "baseline_mean": round(mean_v, 2),
                    "z_score": round(z, 2),
                    "severity": severity,
                    "explanation": explanation,
                })

        # 6. Attributing Suspect Processes
        suspects: List[Dict[str, Any]] = []
        if top_processes:
            if dominant_subsystem == "CPU":
                sorted_procs = sorted(top_processes, key=lambda p: p.get("cpu_percent", 0.0), reverse=True)
                for p in sorted_procs[:3]:
                    if p.get("cpu_percent", 0.0) > 3.0:
                        suspects.append({
                            "pid": p.get("pid"),
                            "name": p.get("name"),
                            "cpu_percent": round(p.get("cpu_percent", 0.0), 1),
                            "memory_percent": round(p.get("memory_percent", 0.0), 2),
                            "reason": f"High CPU utilization: {p.get('cpu_percent', 0.0):.1f}%",
                        })
            elif dominant_subsystem in ("MEMORY", "DISK"):
                sorted_procs = sorted(top_processes, key=lambda p: p.get("memory_percent", 0.0), reverse=True)
                for p in sorted_procs[:3]:
                    if p.get("memory_percent", 0.0) > 2.0:
                        suspects.append({
                            "pid": p.get("pid"),
                            "name": p.get("name"),
                            "cpu_percent": round(p.get("cpu_percent", 0.0), 1),
                            "memory_percent": round(p.get("memory_percent", 0.0), 2),
                            "reason": f"High memory residency: {p.get('memory_percent', 0.0):.2f}%",
                        })
            elif dominant_subsystem == "PROCESS":
                # Look for worker bursts (e.g. python, node, cmd)
                for p in top_processes[:4]:
                    suspects.append({
                        "pid": p.get("pid"),
                        "name": p.get("name"),
                        "cpu_percent": round(p.get("cpu_percent", 0.0), 1),
                        "memory_percent": round(p.get("memory_percent", 0.0), 2),
                        "reason": f"Active worker process in burst pool (Status: {p.get('status', 'running')})",
                    })

        # 7. Formulate Probable Cause, Narrative & Action Hints
        if not is_anomaly:
            category = "NORMAL"
            probable_cause = "Normal Operating Parameters"
            # High confidence in normality
            confidence = min(0.98, max(0.85, 1.0 - 0.05 * max(0.0, max_z_val)))
            summary = "Hardware metrics and process execution parameters align with empirical baseline distributions."
            hints = [
                "System is operating in a healthy state.",
                "Continue standard periodic background telemetry polling.",
            ]
        else:
            category = dominant_subsystem
            # Sigmoid confidence calibration based on deviation strength
            raw_conf = 1.0 / (1.0 + math.exp(-(max_z_val - 2.0)))
            confidence = min(0.98, max(0.65, raw_conf))

            if category == "CPU":
                probable_cause = "CPU Compute Saturation"
                summary = (
                    f"Processor utilization ({cpu_val:.1f}%) and context switching are severely elevated. "
                    f"Worker threads are competing for instruction cycles."
                )
                hints = [
                    "Identify CPU-bound processes and throttle priority.",
                    "Inspect running multithreaded jobs or background compute tasks.",
                    "Verify system cooling to prevent thermal throttling.",
                ]
            elif category == "MEMORY":
                probable_cause = "Memory Pressure & Thrashing"
                summary = (
                    f"Physical RAM ({ram_val:.1f}%) and virtual memory page fault frequency ({pf_val:.0f}/s) "
                    f"exceed stability thresholds. System may enter disk swap thrashing."
                )
                hints = [
                    "Trim working sets of idle background processes.",
                    "Check for unreleased buffers or memory leaks.",
                    "Verify virtual memory paging file allocation.",
                ]
            elif category == "DISK":
                probable_cause = "Disk I/O Bottleneck"
                summary = (
                    f"Secondary storage operations ({disk_w_val:.1f} MB/s write, {disk_r_val:.1f} MB/s read) "
                    f"are saturating storage controller queues."
                )
                hints = [
                    "Identify tasks executing frequent unbuffered synchronous disk flushes.",
                    "Defer heavy disk indexing or logging jobs to off-peak periods.",
                    "Verify disk health (SMART status) for read/write latency spikes.",
                ]
            elif category == "PROCESS":
                probable_cause = "Process Proliferation & Thrashing"
                summary = (
                    f"Active process count ({proc_val:.0f} tasks) has surged beyond normal baseline, "
                    f"increasing kernel scheduler overhead and handle contention."
                )
                hints = [
                    "Terminate orphaned background child processes.",
                    "Implement process pool concurrency caps on worker scripts.",
                ]
            elif category == "NETWORK":
                probable_cause = "Network Bandwidth Congestion"
                summary = (
                    f"Network interface throughput ({telemetry.get('net_recv_kbs', 0.0):.1f} KB/s down, "
                    f"{telemetry.get('net_sent_kbs', 0.0):.1f} KB/s up) indicates heavy socket transfers."
                )
                hints = [
                    "Inspect active network connections and streaming sockets.",
                    "Check for unexpected background data syncs or peer connections.",
                ]
            else:
                probable_cause = "General Workload Stress"
                summary = "Multi-system resource deviation detected."
                hints = ["Review resource distribution across all subsystems."]

        return RCADiagnosis(
            probable_cause=probable_cause,
            category=category,
            confidence=confidence,
            is_anomaly=is_anomaly,
            dominant_metric=max_z_metric,
            max_z_score=max_z_val,
            subsystem_scores=subsystems,
            contributing_factors=factors,
            suspect_processes=suspects,
            clinical_summary=summary,
            recommended_action_hints=hints,
        )

