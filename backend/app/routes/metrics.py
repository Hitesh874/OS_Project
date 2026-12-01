"""
AI-OS Doctor - Telemetry Ingestion & Real-Time Query Routes
Handles high-throughput metric ingestion and persists telemetry snapshots to SQLite/PostgreSQL.
"""

import datetime
import threading
from typing import Dict, List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session
from sqlalchemy import select, desc

from backend.app.core.logging_config import get_logger
from backend.app.core.security import verify_agent_api_key
from backend.app.database.session import get_db
from backend.app.models import Device, SystemMetric, ProcessSnapshot
from backend.app.schemas.metric import (
    TelemetryIngestRequest,
    TelemetryIngestResponse,
    ProcessItemSchema,
    CPUMetricsSchema,
    MemoryMetricsSchema,
    DiskMetricsSchema,
    ProcessMetricsSchema,
    NetworkMetricsSchema,
    DeviceMetadataSchema,
)

logger = get_logger("routes.metrics")
router = APIRouter(prefix="/metrics", tags=["Metrics"])

# In-memory fast cache tier for ultra-low latency dashboard streaming
_latest_metrics_cache: Dict[str, TelemetryIngestRequest] = {}
_cache_lock = threading.Lock()


def parse_iso_datetime(dt_str: str) -> datetime.datetime:
    """Safely converts ISO-8601 timestamp string to datetime object."""
    try:
        if dt_str.endswith("Z"):
            dt_str = dt_str[:-1] + "+00:00"
        return datetime.datetime.fromisoformat(dt_str)
    except Exception as exc:
        logger.warning("Failed to parse ISO timestamp '%s', falling back to UTC now: %s", dt_str, exc)
        return datetime.datetime.now(datetime.timezone.utc)


@router.post(
    "/ingest",
    response_model=TelemetryIngestResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Ingest OS Hardware Telemetry",
)
def ingest_telemetry(
    payload: TelemetryIngestRequest,
    _token: str = Depends(verify_agent_api_key),
    db: Session = Depends(get_db),
):
    """
    Ingests, validates, and persists hardware telemetry into the relational database.
    Updates device online heartbeats and top process snapshots.
    """
    device_id = payload.device_id
    now_utc = datetime.datetime.now(datetime.timezone.utc)
    ts = parse_iso_datetime(payload.timestamp)

    # 1. Device Registration / Heartbeat Upsert
    device = db.execute(select(Device).where(Device.id == device_id)).scalar_one_or_none()
    meta = payload.device_metadata

    if not device:
        device = Device(
            id=device_id,
            device_name=meta.hostname if meta else f"Device-{device_id[:8]}",
            hostname=meta.hostname if meta else "unknown-host",
            os_type=meta.os_type if meta else "unknown-os",
            os_version=meta.os_version if meta else "unknown-version",
            architecture=meta.architecture if meta else None,
            processor=meta.processor if meta else None,
            status="online",
            last_seen_at=now_utc,
            registered_at=now_utc,
        )
        db.add(device)
    else:
        device.last_seen_at = now_utc
        device.status = "online"
        if meta:
            device.hostname = meta.hostname
            device.os_type = meta.os_type
            device.os_version = meta.os_version
            if meta.architecture:
                device.architecture = meta.architecture
            if meta.processor:
                device.processor = meta.processor

    # 2. Persist System Metric Time-Series Row
    metric = SystemMetric(
        device_id=device_id,
        timestamp=ts,
        cpu_percent=payload.cpu.cpu_percent,
        cpu_freq_mhz=payload.cpu.cpu_freq_mhz,
        ctx_switches_per_sec=payload.cpu.ctx_switches_per_sec,
        ram_percent=payload.memory.ram_percent,
        ram_used_mb=payload.memory.ram_used_mb,
        ram_total_mb=payload.memory.ram_total_mb,
        swap_percent=payload.memory.swap_percent,
        page_faults_per_sec=payload.memory.page_faults_per_sec,
        disk_percent=payload.disk.disk_percent,
        disk_read_mbs=payload.disk.disk_read_mbs,
        disk_write_mbs=payload.disk.disk_write_mbs,
        net_sent_kbs=payload.network.net_sent_kbs,
        net_recv_kbs=payload.network.net_recv_kbs,
        process_count=payload.process.process_count,
    )
    db.add(metric)
    db.flush()  # Allocates metric.id for child process foreign keys

    # 3. Persist Top Process Snapshots
    for proc in payload.process.top_processes:
        snapshot = ProcessSnapshot(
            metric_id=metric.id,
            pid=proc.pid,
            name=proc.name,
            cpu_percent=proc.cpu_percent,
            memory_percent=proc.memory_percent,
            num_threads=proc.num_threads,
            status=proc.status,
        )
        db.add(snapshot)

    db.commit()

    # 4. Cache update for real-time reads
    with _cache_lock:
        _latest_metrics_cache[device_id] = payload

    return TelemetryIngestResponse(
        status="success",
        device_id=device_id,
        received_at=now_utc.isoformat(),
        message="Telemetry ingested and persisted to database successfully.",
    )


@router.get(
    "/active",
    summary="Get Most Recently Active Device ID",
)
def get_active_device(db: Session = Depends(get_db)):
    """Auto-discovers the most recently active device streaming telemetry."""
    with _cache_lock:
        if _latest_metrics_cache:
            dev_id = next(reversed(_latest_metrics_cache))
            return {"device_id": dev_id}

    device = db.execute(select(Device).order_by(desc(Device.last_seen_at)).limit(1)).scalar_one_or_none()
    if device:
        return {"device_id": device.id}

    return {"device_id": None}


@router.get(
    "/devices",
    summary="List Registered & Active Monitored Devices",
)
def list_monitored_devices(
    limit: int = Query(default=25, ge=1, le=100),
    db: Session = Depends(get_db),
):
    """Returns monitored workstation devices ordered by most recent telemetry heartbeat."""
    devices = (
        db.execute(select(Device).order_by(desc(Device.last_seen_at)).limit(limit))
        .scalars()
        .all()
    )
    with _cache_lock:
        live_ids = set(_latest_metrics_cache.keys())

    items = [
        {
            "device_id": d.id,
            "device_name": d.device_name,
            "hostname": d.hostname,
            "os_type": d.os_type,
            "os_version": d.os_version,
            "architecture": d.architecture,
            "status": "online" if d.id in live_ids else d.status,
            "is_live": d.id in live_ids,
            "last_seen_at": d.last_seen_at.isoformat() if d.last_seen_at else None,
        }
        for d in devices
    ]
    return {"status": "success", "count": len(items), "devices": items}


@router.get(
    "/{device_id}/latest",
    response_model=TelemetryIngestRequest,
    summary="Get Latest Telemetry Snapshot",
)
def get_latest_metrics(device_id: str, db: Session = Depends(get_db)):
    """Retrieves the most recent telemetry snapshot captured for the specified device."""
    # Fast path: in-memory cache
    with _cache_lock:
        cached = _latest_metrics_cache.get(device_id)
    if cached is not None:
        return cached

    # Database fallback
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
            detail=f"No telemetry records found for device ID '{device_id}'.",
        )

    # Reconstitute TelemetryIngestRequest from database models
    proc_snapshots = (
        db.execute(select(ProcessSnapshot).where(ProcessSnapshot.metric_id == metric.id))
        .scalars()
        .all()
    )

    top_procs = [
        ProcessItemSchema(
            pid=p.pid,
            name=p.name,
            cpu_percent=p.cpu_percent,
            memory_percent=p.memory_percent,
            num_threads=p.num_threads,
            status=p.status,
        )
        for p in proc_snapshots
    ]

    device = db.execute(select(Device).where(Device.id == device_id)).scalar_one_or_none()
    meta = None
    if device:
        meta = DeviceMetadataSchema(
            device_id=device.id,
            hostname=device.hostname,
            os_type=device.os_type,
            os_version=device.os_version,
            architecture=device.architecture or "unknown",
            processor=device.processor or "unknown",
        )

    reconstructed = TelemetryIngestRequest(
        timestamp=metric.timestamp.isoformat(),
        device_id=device_id,
        cpu=CPUMetricsSchema(
            cpu_percent=metric.cpu_percent,
            cpu_percent_per_core=[],
            cpu_freq_mhz=metric.cpu_freq_mhz,
            physical_cores=1,
            logical_cores=1,
            ctx_switches_per_sec=metric.ctx_switches_per_sec,
        ),
        memory=MemoryMetricsSchema(
            ram_total_mb=metric.ram_total_mb,
            ram_used_mb=metric.ram_used_mb,
            ram_available_mb=round(metric.ram_total_mb - metric.ram_used_mb, 2),
            ram_percent=metric.ram_percent,
            swap_percent=metric.swap_percent,
            page_faults_per_sec=metric.page_faults_per_sec,
        ),
        disk=DiskMetricsSchema(
            disk_path="Root",
            disk_total_gb=100.0,
            disk_used_gb=metric.disk_percent,
            disk_free_gb=100.0 - metric.disk_percent,
            disk_percent=metric.disk_percent,
            disk_read_mbs=metric.disk_read_mbs,
            disk_write_mbs=metric.disk_write_mbs,
        ),
        process=ProcessMetricsSchema(
            process_count=metric.process_count,
            running_count=len(top_procs),
            top_processes=top_procs,
        ),
        network=NetworkMetricsSchema(
            net_sent_kbs=metric.net_sent_kbs,
            net_recv_kbs=metric.net_recv_kbs,
        ),
        device_metadata=meta,
    )
    with _cache_lock:
        _latest_metrics_cache[device_id] = reconstructed
    return reconstructed


@router.get(
    "/{device_id}/history",
    summary="Get Historical Telemetry Series",
)
def get_metrics_history(
    device_id: str,
    limit: int = Query(default=50, ge=1, le=500, description="Max historical points to return"),
    db: Session = Depends(get_db),
):
    """Retrieves time-series metrics ordered chronologically for dashboard charts."""
    query = (
        select(SystemMetric)
        .where(SystemMetric.device_id == device_id)
        .order_by(desc(SystemMetric.timestamp))
        .limit(limit)
    )
    records = db.execute(query).scalars().all()

    # Return in ascending chronological order for charts
    history = [
        {
            "id": r.id,
            "timestamp": r.timestamp.isoformat(),
            "cpu_percent": r.cpu_percent,
            "ram_percent": r.ram_percent,
            "ram_used_mb": r.ram_used_mb,
            "disk_percent": r.disk_percent,
            "disk_read_mbs": r.disk_read_mbs,
            "disk_write_mbs": r.disk_write_mbs,
            "net_sent_kbs": r.net_sent_kbs,
            "net_recv_kbs": r.net_recv_kbs,
            "process_count": r.process_count,
            "page_faults_per_sec": r.page_faults_per_sec,
            "ctx_switches_per_sec": r.ctx_switches_per_sec,
        }
        for r in reversed(records)
    ]
    return history


@router.get(
    "/{device_id}/processes",
    response_model=List[ProcessItemSchema],
    summary="Get Top Resource Consuming Processes",
)
def get_device_processes(device_id: str, db: Session = Depends(get_db)):
    """Returns top CPU & RAM processes from the latest snapshot in the database."""
    # Find latest metric record
    query = (
        select(SystemMetric.id)
        .where(SystemMetric.device_id == device_id)
        .order_by(desc(SystemMetric.timestamp))
        .limit(1)
    )
    latest_metric_id = db.execute(query).scalar_one_or_none()

    if not latest_metric_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No process data available for device ID '{device_id}'.",
        )

    snapshots = (
        db.execute(select(ProcessSnapshot).where(ProcessSnapshot.metric_id == latest_metric_id))
        .scalars()
        .all()
    )

    return [
        ProcessItemSchema(
            pid=p.pid,
            name=p.name,
            cpu_percent=p.cpu_percent,
            memory_percent=p.memory_percent,
            num_threads=p.num_threads,
            status=p.status,
        )
        for p in snapshots
    ]
