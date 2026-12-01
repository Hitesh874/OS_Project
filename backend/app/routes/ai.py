"""
AI-OS Doctor - AI Diagnostics, Root-Cause Analysis & Health API Routes
Exposes real-time anomaly detection, degradation risk forecasts, explainable RCA,
transparent health indices, and actionable remediation recommendations.
"""

import json
from typing import Dict, Any, Optional, List
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session
from sqlalchemy import select, desc
from sqlalchemy.exc import IntegrityError

from backend.app.core.logging_config import get_logger
from backend.app.database.session import get_db
from backend.app.models import SystemMetric, AIPrediction, Device, ProcessSnapshot
from ml.inference import AnomalyDetector, DegradationPredictor
from backend.app.services.rca_service import RootCauseAnalysisEngine
from backend.app.services.health_service import OSHealthService
from backend.app.services.recommendation_service import RecommendationEngine

logger = get_logger("routes.ai")
router = APIRouter(prefix="/ai", tags=["AI & Machine Learning"])

# Singleton ML and Diagnostic inference engines
anomaly_detector = AnomalyDetector()
degradation_predictor = DegradationPredictor()
rca_engine = RootCauseAnalysisEngine()
health_service = OSHealthService()


@router.get(
    "/{device_id}/diagnostics",
    summary="Get Real-Time AI Diagnostics, Degradation Risk & Root-Cause Analysis",
)
def get_device_diagnostics(device_id: str, db: Session = Depends(get_db)):
    """
    Evaluates the latest device telemetry snapshot with:
    1. Unsupervised Isolation Forest Anomaly Detection
    2. Supervised Random Forest Degradation Classifier
    3. Multivariate Explainable Root-Cause Analysis (RCA Engine)
    4. Deterministic OS Health Scoring Breakdown
    5. Prioritized AI Remediation Playbooks
    Persists evaluation audit trail to ai_predictions and recommendations tables.
    """
    query = (
        select(SystemMetric)
        .where(SystemMetric.device_id == device_id)
        .order_by(desc(SystemMetric.timestamp))
        .limit(1)
    )
    metric = db.execute(query).scalar_one_or_none()

    if not metric:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No telemetry found to diagnose for device '{device_id}'.",
        )

    payload_dict = {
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

    # Fetch top processes associated with this metric snapshot
    proc_snapshots = (
        db.execute(select(ProcessSnapshot).where(ProcessSnapshot.metric_id == metric.id))
        .scalars()
        .all()
    )
    top_procs = [
        {
            "pid": p.pid,
            "name": p.name,
            "cpu_percent": p.cpu_percent,
            "memory_percent": p.memory_percent,
            "num_threads": p.num_threads,
            "status": p.status,
        }
        for p in proc_snapshots
    ]

    # 1. Unsupervised Anomaly Detection (Isolation Forest)
    anomaly_result = anomaly_detector.detect(payload_dict)
    raw_anom_score = float(anomaly_result.get("anomaly_score", 0.0))
    anomaly_score_norm = raw_anom_score / 100.0 if raw_anom_score > 1.0 else raw_anom_score
    anomaly_score_norm = max(0.0, min(1.0, anomaly_score_norm))

    # 2. Supervised Degradation Prediction (Random Forest)
    degradation_result = degradation_predictor.predict_risk(payload_dict)
    raw_deg_risk = float(
        degradation_result.get("probability", degradation_result.get("degradation_risk", 0.0))
    )
    degradation_prob = raw_deg_risk / 100.0 if raw_deg_risk > 1.0 else raw_deg_risk
    degradation_prob = max(0.0, min(1.0, degradation_prob))

    # 3. Explainable Root-Cause Analysis (RCA Engine)
    rca_result = rca_engine.diagnose(
        telemetry=payload_dict,
        top_processes=top_procs,
        is_ml_anomaly=anomaly_result["is_anomaly"],
        degradation_risk=degradation_prob,
    )

    # 4. Deterministic Transparent OS Health Score
    health_report = health_service.calculate_health(
        telemetry=payload_dict,
        is_anomaly=rca_result.is_anomaly,
        anomaly_score=anomaly_score_norm,
        degradation_risk=degradation_prob,
    )

    # 5. Persist or Update AIPrediction in Relational Database
    existing_pred = (
        db.execute(select(AIPrediction).where(AIPrediction.metric_id == metric.id))
        .scalar_one_or_none()
    )
    factors_json = json.dumps(rca_result.contributing_factors)

    if not existing_pred:
        prediction_record = AIPrediction(
            device_id=device_id,
            metric_id=metric.id,
            timestamp=metric.timestamp,
            is_anomaly=rca_result.is_anomaly,
            anomaly_score=round(anomaly_score_norm, 4),
            degradation_risk=round(degradation_prob, 4),
            probable_cause=rca_result.probable_cause,
            confidence=rca_result.confidence,
            contributing_factors=factors_json,
        )
        db.add(prediction_record)
        try:
            db.flush()
            pred_id = prediction_record.id
        except IntegrityError:
            # Handle concurrent diagnostics request racing on the same metric_id
            db.rollback()
            existing_pred = (
                db.execute(select(AIPrediction).where(AIPrediction.metric_id == metric.id))
                .scalar_one_or_none()
            )
            if existing_pred:
                existing_pred.is_anomaly = rca_result.is_anomaly
                existing_pred.anomaly_score = round(anomaly_score_norm, 4)
                existing_pred.degradation_risk = round(degradation_prob, 4)
                existing_pred.probable_cause = rca_result.probable_cause
                existing_pred.confidence = rca_result.confidence
                existing_pred.contributing_factors = factors_json
                db.flush()
                pred_id = existing_pred.id
            else:
                pred_id = None
    else:
        existing_pred.is_anomaly = rca_result.is_anomaly
        existing_pred.anomaly_score = round(anomaly_score_norm, 4)
        existing_pred.degradation_risk = round(degradation_prob, 4)
        existing_pred.probable_cause = rca_result.probable_cause
        existing_pred.confidence = rca_result.confidence
        existing_pred.contributing_factors = factors_json
        db.flush()
        pred_id = existing_pred.id

    # 6. Generate and Persist Actionable AI Recommendations
    rec_plans = RecommendationEngine.generate_recommendations(
        diagnosis=rca_result,
        degradation_risk=degradation_prob,
    )
    RecommendationEngine.persist_recommendations(
        db=db,
        plans=rec_plans,
        device_id=device_id,
        prediction_id=pred_id,
    )
    db.commit()

    return {
        "device_id": device_id,
        "evaluated_at": metric.timestamp.isoformat(),
        "health_score": health_report.overall_score,
        "health_report": health_report.to_dict(),
        "anomaly_detection": anomaly_result,
        "degradation_prediction": degradation_result,
        "root_cause_analysis": rca_result.to_dict(),
        "recommendations": [p.to_dict() for p in rec_plans],
        "hardware_snapshot": {
            "cpu_percent": metric.cpu_percent,
            "ram_percent": metric.ram_percent,
            "disk_percent": metric.disk_percent,
            "disk_write_mbs": metric.disk_write_mbs,
            "disk_read_mbs": metric.disk_read_mbs,
            "page_faults_per_sec": metric.page_faults_per_sec,
            "process_count": metric.process_count,
        },
    }


@router.get(
    "/{device_id}/health-score",
    summary="Get Transparent OS Health Score Breakdown",
)
def get_device_health_score(device_id: str, db: Session = Depends(get_db)):
    """
    Returns the deterministic health scoring breakdown, component stability indices,
    letter grade, and itemized deductions for the given device.
    """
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
            detail=f"No telemetry records found for device '{device_id}'.",
        )

    telemetry = {
        "cpu_percent": metric.cpu_percent,
        "ram_percent": metric.ram_percent,
        "disk_percent": metric.disk_percent,
        "disk_write_mbs": metric.disk_write_mbs,
        "disk_read_mbs": metric.disk_read_mbs,
        "process_count": metric.process_count,
    }

    # Fetch existing prediction if available
    pred = (
        db.execute(select(AIPrediction).where(AIPrediction.metric_id == metric.id))
        .scalar_one_or_none()
    )
    is_anomaly = pred.is_anomaly if pred else False
    raw_anom = float(pred.anomaly_score) if pred else 0.0
    raw_deg = float(pred.degradation_risk) if pred else 0.0
    anomaly_score = raw_anom / 100.0 if raw_anom > 1.0 else raw_anom
    degradation_risk = raw_deg / 100.0 if raw_deg > 1.0 else raw_deg

    report = health_service.calculate_health(
        telemetry=telemetry,
        is_anomaly=is_anomaly,
        anomaly_score=anomaly_score,
        degradation_risk=degradation_risk,
    )

    return {
        "device_id": device_id,
        "timestamp": metric.timestamp.isoformat(),
        "report": report.to_dict(),
    }


@router.get(
    "/{device_id}/anomalies",
    summary="Get Historical Anomaly Incidents & Root Causes",
)
def get_device_anomalies(
    device_id: str,
    limit: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    """Retrieves chronological incident log of detected anomalies and their probable causes."""
    query = (
        select(AIPrediction)
        .where(AIPrediction.device_id == device_id, AIPrediction.is_anomaly == True)
        .order_by(desc(AIPrediction.timestamp))
        .limit(limit)
    )
    records = db.execute(query).scalars().all()

    incidents = []
    for r in records:
        factors = []
        if r.contributing_factors:
            try:
                factors = json.loads(r.contributing_factors)
            except Exception as exc:
                logger.warning("Failed to parse contributing_factors for prediction %s: %s", r.id, exc)
                factors = []

        incidents.append({
            "id": r.id,
            "metric_id": r.metric_id,
            "timestamp": r.timestamp.isoformat(),
            "anomaly_score": round(r.anomaly_score, 4),
            "degradation_risk": round(r.degradation_risk, 4),
            "probable_cause": r.probable_cause,
            "confidence": round(r.confidence, 4) if r.confidence else None,
            "contributing_factors": factors,
        })

    return {
        "device_id": device_id,
        "total_anomalies": len(incidents),
        "incidents": incidents,
    }
