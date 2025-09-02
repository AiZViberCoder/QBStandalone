"""
Scheduler API routes
"""

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from app.models.auth import UserInfo
from app.services.auth.dependencies import get_current_admin_user
from app.services.scheduler.scheduler_service import scheduler_service

router = APIRouter(prefix="/scheduler", tags=["Scheduler"])


class SchedulerStatus(BaseModel):
    """Scheduler status response model"""

    is_running: bool
    active_tasks: list
    task_status: dict
    intervals: dict


class IntervalUpdate(BaseModel):
    """Interval update request model"""

    task_name: str = Field(..., description="Name of the task to update")
    interval_minutes: int = Field(
        ..., ge=1, le=10080, description="Interval in minutes (1 min to 7 days)"
    )


class ProcessingResult(BaseModel):
    """Manual processing result model"""

    success: bool
    message: str
    metrics: dict = None


@router.get("/status", response_model=SchedulerStatus)
async def get_scheduler_status(
    current_user: UserInfo = Depends(get_current_admin_user),
):
    """
    Get current scheduler status
    """
    status = scheduler_service.get_scheduler_status()
    return SchedulerStatus(**status)


@router.post("/start")
async def start_scheduler(current_user: UserInfo = Depends(get_current_admin_user)):
    """
    Start the automated scheduler
    """
    await scheduler_service.start_scheduler()

    return {
        "message": "Scheduler started successfully",
        "status": scheduler_service.get_scheduler_status(),
    }


@router.post("/stop")
async def stop_scheduler(current_user: UserInfo = Depends(get_current_admin_user)):
    """
    Stop the automated scheduler
    """
    await scheduler_service.stop_scheduler()

    return {
        "message": "Scheduler stopped successfully",
        "status": scheduler_service.get_scheduler_status(),
    }


@router.post("/restart")
async def restart_scheduler(current_user: UserInfo = Depends(get_current_admin_user)):
    """
    Restart the automated scheduler
    """
    await scheduler_service.stop_scheduler()
    await scheduler_service.start_scheduler()

    return {
        "message": "Scheduler restarted successfully",
        "status": scheduler_service.get_scheduler_status(),
    }


@router.put("/interval")
async def update_task_interval(
    request: IntervalUpdate, current_user: UserInfo = Depends(get_current_admin_user)
):
    """
    Update interval for a specific scheduled task
    Note: Requires scheduler restart to take effect
    """
    scheduler_service.update_interval(request.task_name, request.interval_minutes)

    return {
        "message": f"Interval for {request.task_name} updated to {request.interval_minutes} minutes",
        "note": "Restart scheduler for changes to take effect",
        "current_intervals": scheduler_service.intervals,
    }


@router.post("/trigger/processing", response_model=ProcessingResult)
async def trigger_manual_processing(
    current_user: UserInfo = Depends(get_current_admin_user),
):
    """
    Manually trigger transaction processing
    """
    result = await scheduler_service.trigger_manual_processing()
    return ProcessingResult(**result)


@router.get("/tasks")
async def get_available_tasks(current_user: UserInfo = Depends(get_current_admin_user)):
    """
    Get list of available scheduled tasks and their descriptions
    """
    return {
        "available_tasks": {
            "transaction_processing": {
                "description": "Automated transaction processing from external database",
                "default_interval": 30,
                "current_interval": scheduler_service.intervals[
                    "transaction_processing"
                ],
            },
            "health_check": {
                "description": "System health monitoring and alerts",
                "default_interval": 5,
                "current_interval": scheduler_service.intervals["health_check"],
            },
            "cleanup": {
                "description": "Cleanup old metrics and temporary data",
                "default_interval": 360,
                "current_interval": scheduler_service.intervals["cleanup"],
            },
        }
    }
