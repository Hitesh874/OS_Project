"""
AI-OS Doctor - OS Stress Lab API Routes
Exposes controlled failure injection endpoints for real-time demonstration
of AI anomaly detection, RCA attribution, and recovery loops.
"""

from fastapi import APIRouter, HTTPException, status
from backend.app.schemas.stress import StressTriggerRequest, StressStatusResponse
from backend.app.services.stress_lab_service import StressLabManager

router = APIRouter(prefix="/stress-lab", tags=["OS Stress Lab"])

# Singleton stress lab manager
lab_manager = StressLabManager()


@router.post(
    "/trigger",
    summary="Trigger Controlled Synthetic Hardware Stress Mode",
)
def trigger_stress_test(payload: StressTriggerRequest):
    """
    Spawns an isolated background synthetic stress worker on the host machine.
    Enforces a strict safety timeout cap (max 20 seconds).
    Available test types: CPU, MEMORY, DISK, BURST.
    """
    try:
        result = lab_manager.trigger(
            test_type=payload.test_type,
            duration_seconds=payload.duration_seconds,
        )
        return {"status": "success", "data": result}
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to launch stress test: {e}",
        )


@router.get(
    "/status",
    response_model=StressStatusResponse,
    summary="Get Stress Lab Real-Time Status",
)
def get_stress_status():
    """
    Queries whether any synthetic workload is currently active,
    including elapsed time and remaining countdown.
    """
    status_info = lab_manager.get_status()
    return StressStatusResponse(**status_info)


@router.post(
    "/stop",
    summary="Emergency Abort All Active Stress Workloads",
)
def stop_stress_test():
    """
    Immediately terminates any active stress processes and reclaims system resources.
    """
    result = lab_manager.stop()
    return {"status": "success", "data": result}

