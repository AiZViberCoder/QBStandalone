"""
Transaction processing API routes
"""

from typing import Optional

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, status
from pydantic import BaseModel, Field

from app.models.auth import UserInfo
from app.services.auth.dependencies import (
    get_current_admin_user,
    require_write_permission,
)
from app.services.transactions.processor import TransactionProcessor

router = APIRouter(prefix="/transactions", tags=["Transactions"])

# Initialize processor
transaction_processor = TransactionProcessor()


class ProcessTransactionsRequest(BaseModel):
    """Request model for processing transactions"""

    client_id: Optional[str] = Field(None, description="Optional client ID filter")
    batch_size: Optional[int] = Field(
        None, ge=1, le=1000, description="Batch size override"
    )


class ProcessingMetricsResponse(BaseModel):
    """Response model for processing metrics"""

    batch_id: str
    start_time: str
    end_time: Optional[str] = None
    total_transactions: int
    processed_count: int
    success_count: int
    failure_count: int
    skipped_count: int
    errors: list = []

    @property
    def success_rate(self) -> float:
        """Calculate success rate"""
        if self.processed_count == 0:
            return 0.0
        return (self.success_count / self.processed_count) * 100


class ProcessingStatusResponse(BaseModel):
    """Response model for processing status"""

    is_processing: bool
    active_batches: list
    processing_stats: dict


@router.post("/process", response_model=ProcessingMetricsResponse)
async def process_transactions(
    request: ProcessTransactionsRequest,
    current_user: UserInfo = Depends(require_write_permission),
):
    """
    Process a batch of transactions from external database
    """
    try:
        metrics = await transaction_processor.process_transactions_batch_async(
            client_id=request.client_id, batch_size=request.batch_size
        )

        return ProcessingMetricsResponse(
            batch_id=metrics.batch_id,
            start_time=metrics.start_time.isoformat(),
            end_time=metrics.end_time.isoformat() if metrics.end_time else None,
            total_transactions=metrics.total_transactions,
            processed_count=metrics.processed_count,
            success_count=metrics.success_count,
            failure_count=metrics.failure_count,
            skipped_count=metrics.skipped_count,
            errors=[error for error in metrics.errors],
        )

    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to process transactions: {str(e)}",
        )


@router.post("/process-background")
async def process_transactions_background(
    background_tasks: BackgroundTasks,
    request: ProcessTransactionsRequest,
    current_user: UserInfo = Depends(require_write_permission),
):
    """
    Start background processing of transactions
    """

    async def process_task():
        await transaction_processor.process_transactions_batch_async(
            client_id=request.client_id, batch_size=request.batch_size
        )

    background_tasks.add_task(process_task)

    return {
        "message": "Transaction processing started in background",
        "client_id": request.client_id,
        "batch_size": request.batch_size,
    }


@router.get("/status", response_model=ProcessingStatusResponse)
async def get_processing_status(
    current_user: UserInfo = Depends(get_current_admin_user),
):
    """
    Get current processing status and metrics
    """
    return ProcessingStatusResponse(
        is_processing=len(transaction_processor._active_batches) > 0,
        active_batches=list(transaction_processor._active_batches),
        processing_stats={
            batch_id: {
                "batch_id": metrics.batch_id,
                "start_time": metrics.start_time.isoformat(),
                "end_time": metrics.end_time.isoformat() if metrics.end_time else None,
                "processed_count": metrics.processed_count,
                "success_count": metrics.success_count,
                "failure_count": metrics.failure_count,
            }
            for batch_id, metrics in transaction_processor._processing_stats.items()
        },
    )


@router.get("/metrics/{batch_id}")
async def get_batch_metrics(
    batch_id: str, current_user: UserInfo = Depends(get_current_admin_user)
):
    """
    Get metrics for a specific batch
    """
    if batch_id not in transaction_processor._processing_stats:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail=f"Batch {batch_id} not found"
        )

    metrics = transaction_processor._processing_stats[batch_id]

    return ProcessingMetricsResponse(
        batch_id=metrics.batch_id,
        start_time=metrics.start_time.isoformat(),
        end_time=metrics.end_time.isoformat() if metrics.end_time else None,
        total_transactions=metrics.total_transactions,
        processed_count=metrics.processed_count,
        success_count=metrics.success_count,
        failure_count=metrics.failure_count,
        skipped_count=metrics.skipped_count,
        errors=metrics.errors,
    )


@router.get("/external/health")
async def check_external_db_connection(
    current_user: UserInfo = Depends(get_current_admin_user),
):
    """
    Check connectivity to external database
    """
    try:
        from app.services.transactions.reader import TransactionReader

        reader = TransactionReader()

        # Simple connectivity test
        async with reader.get_session() as session:
            result = await session.execute("SELECT 1")
            await result.fetchone()

        return {
            "status": "healthy",
            "message": "External database connection successful",
            "timestamp": time.time(),
        }

    except Exception as e:
        return {
            "status": "unhealthy",
            "message": f"External database connection failed: {str(e)}",
            "timestamp": time.time(),
        }
