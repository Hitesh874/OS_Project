"""
AI-OS Doctor - AI Recommendation Engine
Translates Root-Cause Attributions into prioritized, actionable, non-destructive remediation playbooks.
"""

import json
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Any
from sqlalchemy.orm import Session
from sqlalchemy import select, desc

from backend.app.models import Recommendation, AIPrediction
from backend.app.services.rca_service import RCADiagnosis


@dataclass
class RemediationPlan:
    """Actionable recommendation playbook item."""
    category: str  # MEMORY, CPU, DISK, PROCESS, NORMAL
    title: str
    impact_level: str  # HIGH, MEDIUM, LOW
    priority: int      # 1 (Critical) to 3 (Advisory)
    safe_action_type: str
    estimated_recovery_delta: str
    action_steps: List[str]
    safety_rationale: str
    culprit_context: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "category": self.category,
            "title": self.title,
            "impact_level": self.impact_level,
            "priority": self.priority,
            "safe_action_type": self.safe_action_type,
            "estimated_recovery_delta": self.estimated_recovery_delta,
            "action_steps": self.action_steps,
            "safety_rationale": self.safety_rationale,
            "culprit_context": self.culprit_context,
        }


class RecommendationEngine:
    """
    Expert Rule-Based AI Recommendation Engine.
    Maps diagnosed operating system bottlenecks and failure trajectories
    to domain-informed, non-destructive remediation playbooks.
    """

    @staticmethod
    def generate_recommendations(
        diagnosis: RCADiagnosis,
        degradation_risk: float = 0.0,
    ) -> List[RemediationPlan]:
        """
        Synthesizes prioritized remediation recommendations based on the root-cause analysis
        and culprit processes.
        """
        if degradation_risk > 1.0:
            degradation_risk = degradation_risk / 100.0
        degradation_risk = max(0.0, min(1.0, float(degradation_risk)))

        plans: List[RemediationPlan] = []
        cat = diagnosis.category
        suspects = diagnosis.suspect_processes

        # Format culprit string if suspects exist
        culprit_str = None
        if suspects:
            culprit_str = ", ".join(
                f"{s.get('name', 'unknown')} (PID {s.get('pid')})" for s in suspects[:3]
            )

        # -------------------------------------------------------------
        # 1. MEMORY PRESSURE & THRASHING PLAYBOOK
        # -------------------------------------------------------------
        if cat == "MEMORY":
            step1 = f"Inspect memory residency of dominant processes: {culprit_str}." if culprit_str else (
                "Identify top memory-intensive processes using OS Task Manager or psutil."
            )
            plans.append(
                RemediationPlan(
                    category="MEMORY",
                    title="Trim Process Working Sets & Evict Disposable Standby Buffers",
                    impact_level="HIGH",
                    priority=1,
                    safe_action_type="TRIM_MEMORY_WORKING_SETS",
                    estimated_recovery_delta="+18 to +28 Health Pts (RAM: -15%, Faults: -80%)",
                    action_steps=[
                        step1,
                        "Request kernel working set trimming via native Windows `EmptyWorkingSet` memory API.",
                        "Evict disposable browser and application cache pages to restore standby memory pool.",
                        "Verify virtual memory paging file allocation (`pagefile.sys`) is system-managed.",
                        "If memory pressure persists above 85%, throttle background worker batch sizes.",
                    ],
                    safety_rationale=(
                        "Non-destructive operation: Working set trimming reclaims unreferenced pages "
                        "into standby cache without terminating any running process."
                    ),
                    culprit_context=culprit_str,
                )
            )

            if degradation_risk >= 0.70:
                plans.append(
                    RemediationPlan(
                        category="MEMORY",
                        title="Prevent Virtual Memory Thrashing & Swap Contention",
                        impact_level="MEDIUM",
                        priority=2,
                        safe_action_type="OPTIMIZE_PAGING_CONFIG",
                        estimated_recovery_delta="+10 to +15 Health Pts",
                        action_steps=[
                            "Check disk paging write rates to ensure hard drive I/O is not saturated by swap.",
                            "Close idle browser tabs or restart background development server workers.",
                        ],
                        safety_rationale="User-controlled workload reduction; preserves unsaved process state.",
                        culprit_context=culprit_str,
                    )
                )

        # -------------------------------------------------------------
        # 2. CPU COMPUTE SATURATION PLAYBOOK
        # -------------------------------------------------------------
        elif cat == "CPU":
            step1 = f"Identify CPU-bound worker threads in: {culprit_str}." if culprit_str else (
                "Identify CPU-saturating compute processes using Process Explorer."
            )
            plans.append(
                RemediationPlan(
                    category="CPU",
                    title="De-escalate Scheduler Contention & Throttle Thread Priority",
                    impact_level="HIGH",
                    priority=1,
                    safe_action_type="THROTTLE_THREAD_PRIORITY",
                    estimated_recovery_delta="+25 to +40 Health Pts (CPU: -35%, Switches: -40%)",
                    action_steps=[
                        step1,
                        "Lower execution priority of background worker processes from Normal to Below Normal / Idle.",
                        "Cap multithreaded worker pools to `max(1, logical_cores - 2)` to eliminate thread thrashing.",
                        "Verify system ventilation and thermal profiles to prevent hardware thermal throttling.",
                        "Yield execution quantum to primary interactive GUI applications.",
                    ],
                    safety_rationale=(
                        "Non-destructive operation: De-prioritizing threads allows foreground apps to respond "
                        "without terminating background tasks."
                    ),
                    culprit_context=culprit_str,
                )
            )

        # -------------------------------------------------------------
        # 3. DISK I/O BOTTLENECK PLAYBOOK
        # -------------------------------------------------------------
        elif cat == "DISK":
            plans.append(
                RemediationPlan(
                    category="DISK",
                    title="Relieve Storage Queue Contention & Buffer Disk I/O",
                    impact_level="MEDIUM",
                    priority=1,
                    safe_action_type="DEFER_DISK_FLUSH_BUFFERS",
                    estimated_recovery_delta="+15 to +22 Health Pts (Disk I/O: -80%)",
                    action_steps=[
                        "Identify tasks executing unbuffered synchronous disk writes (`O_SYNC` / `FILE_FLAG_WRITE_THROUGH`).",
                        "Switch telemetry logging and file flushes from synchronous to buffered batching.",
                        "Defer heavy disk indexing, automatic antivirus full scans, or defragmentation tasks.",
                        "Inspect secondary drive SMART health counters for elevated read/write latencies.",
                    ],
                    safety_rationale=(
                        "Preserves data integrity: Batching I/O writes buffers data in RAM before flushing to physical disk."
                    ),
                    culprit_context=culprit_str,
                )
            )

        # -------------------------------------------------------------
        # 4. PROCESS PROLIFERATION & BURST PLAYBOOK
        # -------------------------------------------------------------
        elif cat == "PROCESS":
            plans.append(
                RemediationPlan(
                    category="PROCESS",
                    title="Prune Orphaned Subprocesses & Cap Concurrency Pools",
                    impact_level="MEDIUM",
                    priority=1,
                    safe_action_type="CLEAN_ORPHANED_WORKERS",
                    estimated_recovery_delta="+12 to +18 Health Pts (Processes: -15)",
                    action_steps=[
                        "Enumerate spawned subprocess trees and identify orphaned tasks with terminated parent PIDs.",
                        "Close stale inter-process communication (IPC) pipe handles and sub-worker sockets.",
                        "Enforce hard concurrency limits on worker pools in execution scripts.",
                        "Request user confirmation before terminating any user-initiated process.",
                    ],
                    safety_rationale=(
                        "Non-destructive: Cleans only orphaned, disowned test workers; prompts for user confirmation."
                    ),
                    culprit_context=culprit_str,
                )
            )

        # -------------------------------------------------------------
        # 5. NORMAL / BASELINE PLAYBOOK
        # -------------------------------------------------------------
        else:
            plans.append(
                RemediationPlan(
                    category="NORMAL",
                    title="Nominal Operating Baseline - Maintain Observability",
                    impact_level="LOW",
                    priority=3,
                    safe_action_type="MAINTAIN_OBSERVABILITY",
                    estimated_recovery_delta="Nominal (0 Health Delta Required)",
                    action_steps=[
                        "Hardware and OS execution telemetry align with normal empirical distributions.",
                        "Maintain standard 5-second background agent sampling interval.",
                        "No intervention required.",
                    ],
                    safety_rationale="Passive monitoring: zero active intervention required.",
                    culprit_context=None,
                )
            )

        return plans

    @staticmethod
    def persist_recommendations(
        db: Session,
        plans: List[RemediationPlan],
        device_id: str,
        prediction_id: Optional[int] = None,
    ) -> List[Recommendation]:
        """
        Stores generated recommendations in the database, updating existing ones
        for the given prediction if already present.
        """
        persisted_records = []
        for plan in plans:
            # Check for duplicate recommendation for this prediction & title
            existing = None
            if prediction_id:
                existing = (
                    db.execute(
                        select(Recommendation).where(
                            Recommendation.prediction_id == prediction_id,
                            Recommendation.category == plan.category,
                            Recommendation.title == plan.title,
                        )
                    )
                    .scalar_one_or_none()
                )

            action_steps_json = json.dumps(plan.action_steps)
            if not existing:
                rec = Recommendation(
                    device_id=device_id,
                    prediction_id=prediction_id,
                    category=plan.category,
                    title=plan.title,
                    action_steps=action_steps_json,
                    impact_level=plan.impact_level,
                )
                db.add(rec)
                persisted_records.append(rec)
            else:
                existing.action_steps = action_steps_json
                existing.impact_level = plan.impact_level
                persisted_records.append(existing)

        db.commit()
        return persisted_records

    @staticmethod
    def get_device_recommendations(
        db: Session,
        device_id: str,
        limit: int = 10,
    ) -> List[Dict[str, Any]]:
        """Retrieves chronological recommendations for the specified device."""
        query = (
            select(Recommendation)
            .where(Recommendation.device_id == device_id)
            .order_by(desc(Recommendation.timestamp))
            .limit(limit)
        )
        records = db.execute(query).scalars().all()

        results = []
        for r in records:
            steps = []
            if r.action_steps:
                try:
                    steps = json.loads(r.action_steps)
                except Exception:
                    steps = [r.action_steps]

            results.append({
                "id": r.id,
                "prediction_id": r.prediction_id,
                "device_id": r.device_id,
                "timestamp": r.timestamp.isoformat(),
                "category": r.category,
                "title": r.title,
                "impact_level": r.impact_level,
                "action_steps": steps,
            })
        return results

