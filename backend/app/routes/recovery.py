"""
AI-OS Doctor - AI Recommendations & Safe Recovery Routes
Exposes non-destructive remediation playbooks, projected physics simulations,
controlled live remediation, and recovery execution audits.
"""

import json
from typing import Dict, Any, List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session
from sqlalchemy import select, desc

from backend.app.core.logging_config import get_logger
from backend.app.database.session import get_db
from backend.app.models import Recommendation, AIPrediction, Device, SystemMetric, RecoveryLog
from backend.app.services.recommendation_service import RecommendationEngine
from backend.app.services.recovery_service import SafeRecoveryEngine
from backend.app.schemas.recovery import (
    RecoverySimulateRequest,
    RecoveryExecuteRequest,
    RecoverySimulationResponse,
)

logger = get_logger("routes.recovery")
router = APIRouter(prefix="/recovery", tags=["Self-Recovery & Recommendations"])

# Singleton recovery engine
recovery_engine = SafeRecoveryEngine()


@router.get(
    "/{device_id}/recommendations",
    summary="Get Active AI Remediation Recommendations",
)
def get_device_recommendations(
    device_id: str,
    limit: int = Query(default=10, ge=1, le=50),
    db: Session = Depends(get_db),
):
    """
    Retrieves prioritized, actionable remediation playbooks generated for the specified device.
    Includes action steps, category, and expected recovery impact.
    """
    device = db.execute(select(Device).where(Device.id == device_id)).scalar_one_or_none()
    if not device:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Device '{device_id}' not found.",
        )

    recommendations = RecommendationEngine.get_device_recommendations(
        db=db,
        device_id=device_id,
        limit=limit,
    )

    return {
        "status": "success",
        "device_id": device_id,
        "count": len(recommendations),
        "recommendations": recommendations,
    }


@router.get(
    "/{device_id}/recommendations/{rec_id}",
    summary="Get Single Recommendation Detail",
)
def get_recommendation_detail(
    device_id: str,
    rec_id: int,
    db: Session = Depends(get_db),
):
    """Returns granular details for a specific remediation recommendation."""
    rec = (
        db.execute(
            select(Recommendation).where(
                Recommendation.id == rec_id,
                Recommendation.device_id == device_id,
            )
        )
        .scalar_one_or_none()
    )

    if not rec:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Recommendation #{rec_id} not found for device '{device_id}'.",
        )

    steps = []
    if rec.action_steps:
        try:
            steps = json.loads(rec.action_steps)
        except Exception:
            steps = [rec.action_steps]

    return {
        "status": "success",
        "data": {
            "id": rec.id,
            "prediction_id": rec.prediction_id,
            "device_id": rec.device_id,
            "timestamp": rec.timestamp.isoformat(),
            "category": rec.category,
            "title": rec.title,
            "impact_level": rec.impact_level,
            "action_steps": steps,
        },
    }


@router.post(
    "/{device_id}/simulate",
    summary="Simulate Non-Destructive Self-Recovery Trajectory",
)
def simulate_self_recovery(
    device_id: str,
    payload: RecoverySimulateRequest,
    db: Session = Depends(get_db),
):
    """
    Simulates applying a recommended self-recovery procedure.
    Calculates projected post-remediation metrics, estimated health score delta,
    and logs the simulation event to the recovery_logs database table.
    """
    # 1. Fetch latest hardware metric snapshot
    metric = (
        db.execute(
            select(SystemMetric)
            .where(SystemMetric.device_id == device_id)
            .order_by(desc(SystemMetric.timestamp))
            .limit(1)
        )
        .scalar_one_or_none()
    )

    if not metric:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No telemetry records found for device '{device_id}' to simulate recovery.",
        )

    # 2. Fetch latest AI prediction for degradation risk
    pred = (
        db.execute(select(AIPrediction).where(AIPrediction.metric_id == metric.id))
        .scalar_one_or_none()
    )
    raw_risk = float(pred.degradation_risk) if pred else 0.50
    current_risk = raw_risk / 100.0 if raw_risk > 1.0 else raw_risk
    current_risk = max(0.0, min(1.0, current_risk))

    telemetry = {
        "cpu_percent": metric.cpu_percent,
        "ram_percent": metric.ram_percent,
        "disk_percent": metric.disk_percent,
        "disk_write_mbs": metric.disk_write_mbs,
        "disk_read_mbs": metric.disk_read_mbs,
        "net_sent_kbs": metric.net_sent_kbs,
        "net_recv_kbs": metric.net_recv_kbs,
        "process_count": metric.process_count,
        "ctx_switches_per_sec": metric.ctx_switches_per_sec,
        "page_faults_per_sec": metric.page_faults_per_sec,
        "swap_percent": metric.swap_percent or 0.0,
    }

    # 3. Execute recovery simulation
    sim_result = recovery_engine.simulate_recovery(
        current_metrics=telemetry,
        action_type=payload.action_type,
        current_risk=current_risk,
    )

    # 4. Log simulation to recovery_logs audit table
    recovery_engine.persist_recovery_log(
        db=db,
        device_id=device_id,
        action_name=f"SIMULATE_{payload.action_type}",
        is_simulated=True,
        metrics_before=sim_result.metrics_before,
        metrics_after=sim_result.metrics_after,
        health_delta=float(sim_result.health_delta),
        recommendation_id=payload.recommendation_id,
    )

    return {
        "status": "success",
        "device_id": device_id,
        "simulation": sim_result.to_dict(),
    }


@router.post(
    "/{device_id}/execute",
    summary="Safely Execute Non-Destructive Remediation",
)
def execute_safe_recovery(
    device_id: str,
    payload: RecoveryExecuteRequest,
    db: Session = Depends(get_db),
):
    """
    Safely executes a non-destructive remediation procedure on the operating system.
    Enforces process protection whitelists and human confirmation requirements.
    Logs execution to the recovery_logs database table.
    """
    # 1. Capture snapshot before execution
    metric = (
        db.execute(
            select(SystemMetric)
            .where(SystemMetric.device_id == device_id)
            .order_by(desc(SystemMetric.timestamp))
            .limit(1)
        )
        .scalar_one_or_none()
    )

    m_before = {}
    if metric:
        m_before = {
            "cpu_percent": metric.cpu_percent,
            "ram_percent": metric.ram_percent,
            "disk_percent": metric.disk_percent,
            "disk_write_mbs": metric.disk_write_mbs,
            "process_count": metric.process_count,
        }

    # 2. Execute safe action
    exec_result = recovery_engine.execute_safe_action(
        action_type=payload.action_type,
        target_pid=payload.target_pid,
        user_confirmed=payload.user_confirmed,
    )

    if not exec_result["success"]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=exec_result.get("error", "Failed to execute recovery action."),
        )

    # 3. Log real execution to recovery_logs audit table
    nominal_delta = 0.0 if (payload.action_type or "").upper() == "MAINTAIN_OBSERVABILITY" else 15.0
    recovery_engine.persist_recovery_log(
        db=db,
        device_id=device_id,
        action_name=payload.action_type,
        is_simulated=False,
        metrics_before=m_before,
        metrics_after=m_before,  # Post-metrics will update on next telemetry ingest
        health_delta=nominal_delta,
        recommendation_id=None,
    )

    return {
        "status": "success",
        "device_id": device_id,
        "execution": exec_result,
    }


@router.get(
    "/{device_id}/history",
    summary="Get Recovery Simulation & Remediation History",
)
def get_recovery_history(
    device_id: str,
    limit: int = Query(default=10, ge=1, le=50),
    db: Session = Depends(get_db),
):
    """Retrieves chronological history of recovery simulations and executions for a device."""
    history = recovery_engine.get_recovery_history(
        db=db,
        device_id=device_id,
        limit=limit,
    )

    return {
        "status": "success",
        "device_id": device_id,
        "count": len(history),
        "history": history,
    }
