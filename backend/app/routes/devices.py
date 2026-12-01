"""
AI-OS Doctor - Device Enrollment & Multi-Tenant Management Routes
Handles workstation registration, cryptographic API key issuance, and device inventories.
"""

import uuid
import datetime
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session
from sqlalchemy import select, desc

from backend.app.database.session import get_db
from backend.app.models.user import User
from backend.app.models.device import Device
from backend.app.core.security import (
    get_current_user,
    generate_device_api_key,
    hash_api_key,
)
from backend.app.schemas.device import (
    DeviceEnrollRequest,
    DeviceEnrollResponse,
    DeviceSummaryItem,
)

router = APIRouter(prefix="/devices", tags=["Workstation Devices"])


@router.post(
    "/enroll",
    response_model=DeviceEnrollResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Enroll Workstation & Issue Device API Key",
)
def enroll_device(
    payload: DeviceEnrollRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Enrolls a client workstation under the authenticated operator account.
    Generates a cryptographically strong 256-bit API key.
    The plaintext API key is returned exactly once; its SHA-256 hash is persisted.
    """
    dev_id = str(uuid.uuid4())
    plain_api_key = generate_device_api_key()
    key_hash = hash_api_key(plain_api_key)
    now_utc = datetime.datetime.now(datetime.timezone.utc)

    device = Device(
        id=dev_id,
        user_id=current_user.id,
        device_name=payload.device_name,
        hostname=payload.hostname,
        os_type=payload.os_type,
        os_version=payload.os_version,
        architecture=payload.architecture or "x86_64",
        processor=payload.processor or "Unknown Processor",
        api_key_hash=key_hash,
        status="enrolled",
        last_seen_at=now_utc,
        registered_at=now_utc,
    )
    db.add(device)
    db.commit()

    return DeviceEnrollResponse(
        status="success",
        device_id=dev_id,
        device_name=payload.device_name,
        api_key=plain_api_key,
        status_label="enrolled",
        message="Device enrolled successfully. Configure this API key in your agent's config.",
    )


@router.get(
    "",
    response_model=List[DeviceSummaryItem],
    summary="List Enrolled Devices for Current Operator",
)
def list_user_devices(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Retrieves all hardware devices registered under the authenticated operator account.
    """
    devices = (
        db.execute(
            select(Device)
            .where(Device.user_id == current_user.id)
            .order_by(desc(Device.registered_at))
        )
        .scalars()
        .all()
    )

    return [
        DeviceSummaryItem(
            id=d.id,
            device_name=d.device_name,
            hostname=d.hostname,
            os_type=d.os_type,
            os_version=d.os_version,
            architecture=d.architecture,
            status=d.status,
            registered_at=d.registered_at.isoformat() if d.registered_at else "",
            last_seen_at=d.last_seen_at.isoformat() if d.last_seen_at else "",
        )
        for d in devices
    ]


@router.get(
    "/{device_id}",
    response_model=DeviceSummaryItem,
    summary="Get Granular Device Details",
)
def get_device_details(
    device_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Returns workstation metadata for a specific device owned by the operator.
    """
    device = (
        db.execute(
            select(Device).where(
                Device.id == device_id,
                Device.user_id == current_user.id,
            )
        )
        .scalar_one_or_none()
    )

    if not device:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Device '{device_id}' not found or access denied.",
        )

    return DeviceSummaryItem(
        id=device.id,
        device_name=device.device_name,
        hostname=device.hostname,
        os_type=device.os_type,
        os_version=device.os_version,
        architecture=device.architecture,
        status=device.status,
        registered_at=device.registered_at.isoformat() if device.registered_at else "",
        last_seen_at=device.last_seen_at.isoformat() if device.last_seen_at else "",
    )

