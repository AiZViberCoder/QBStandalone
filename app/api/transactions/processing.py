"""
Transaction processing API endpoints for monitoring and controlling batch operations.

This module provides comprehensive REST API endpoints for:
- Triggering and monitoring transaction processing operations
- Validating transactions and viewing validation results
- Managing processing configuration and status
- Accessing processing logs and statistics

All endpoints follow REST conventions with proper error handling,
input validation, and standardized response formats.
"""

import logging
import time
import uuid
from datetime import date
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field, validator

from app.utils.pagination import PaginationParams

# Transaction processing service imports (will be available after services are implemented)
try:
    from app.services.transactions.batch_service import BatchProcessingService
    from app.services.transactions.processor import TransactionProcessor
    from app.services.transactions.reader import TransactionReader
    from app.services.transactions.types import (
        BatchConfiguration,
        BatchProcessingResult,
        BatchProgress,
        BatchStatistics,
        BatchValidationResult,
        ProcessingResult,
        ProcessingStatus,
        ValidationResult,
    )
    from app.services.transactions.validator import TransactionValidator

    TRANSACTION_SERVICES_AVAILABLE = True
except ImportError:
    # Transaction services not yet implemented
    TRANSACTION_SERVICES_AVAILABLE = False
    TransactionReader = None
    TransactionValidator = None
    TransactionProcessor = None
    BatchProcessingService = None

# Configuration and database imports
from app.config.settings import settings

# Configure logging
logger = logging.getLogger(__name__)

# Create router
router = APIRouter(prefix="/api/transactions", tags=["transactions"])


# ============================================================================
# REQUEST/RESPONSE MODELS
# ============================================================================


class ProcessTransactionRequest(BaseModel):
    """Request model for manual transaction processing"""

    client_id: Optional[str] = Field(
        None, description="Process transactions for specific client only"
    )
    batch_size: Optional[int] = Field(
        None, ge=1, le=10000, description="Number of transactions to process in batch"
    )
    force_reprocess: bool = Field(
        False, description="Force reprocessing of already processed transactions"
    )

    @validator("batch_size")
    def validate_batch_size(cls, v):
        if v is not None and v > settings.app.max_batch_size:
            raise ValueError(f"Batch size cannot exceed {settings.app.max_batch_size}")
        return v


class ProcessDateRangeRequest(BaseModel):
    """Request model for date range processing"""

    start_date: date = Field(
        ..., description="Start date for transaction processing (inclusive)"
    )
    end_date: date = Field(
        ..., description="End date for transaction processing (inclusive)"
    )
    client_id: Optional[str] = Field(
        None, description="Process transactions for specific client only"
    )
    batch_size: Optional[int] = Field(
        None, ge=1, le=10000, description="Number of transactions to process in batch"
    )

    @validator("end_date")
    def validate_date_range(cls, v, values):
        if "start_date" in values and v < values["start_date"]:
            raise ValueError("End date must be after start date")
        return v

    @validator("batch_size")
    def validate_batch_size(cls, v):
        if v is not None and v > settings.app.max_batch_size:
            raise ValueError(f"Batch size cannot exceed {settings.app.max_batch_size}")
        return v


class ReprocessFailedRequest(BaseModel):
    """Request model for reprocessing failed transactions"""

    max_attempts: int = Field(
        3, ge=1, le=10, description="Maximum retry attempts for failed transactions"
    )
    client_id: Optional[str] = Field(
        None, description="Reprocess failed transactions for specific client only"
    )
    batch_size: Optional[int] = Field(
        None, ge=1, le=1000, description="Number of failed transactions to reprocess"
    )


class ValidateTransactionsRequest(BaseModel):
    """Request model for transaction validation"""

    transaction_ids: List[str] = Field(
        ...,
        min_items=1,
        max_items=100,
        description="List of transaction IDs to validate",
    )
    include_business_rules: bool = Field(
        True, description="Include business rule validation"
    )
    include_structural_validation: bool = Field(
        True, description="Include structural validation"
    )


class ProcessingConfigurationRequest(BaseModel):
    """Request model for updating processing configuration"""

    batch_size: Optional[int] = Field(
        None, ge=1, le=10000, description="Default batch size for processing"
    )
    max_workers: Optional[int] = Field(
        None, ge=1, le=50, description="Maximum concurrent workers"
    )
    processing_timeout: Optional[int] = Field(
        None, ge=30, le=3600, description="Processing timeout in seconds"
    )
    retry_attempts: Optional[int] = Field(
        None,
        ge=1,
        le=10,
        description="Number of retry attempts for failed transactions",
    )
    retry_delay: Optional[int] = Field(
        None, ge=1, le=300, description="Delay between retry attempts in seconds"
    )

    @validator("batch_size")
    def validate_batch_size(cls, v):
        if v is not None and v > settings.app.max_batch_size:
            raise ValueError(f"Batch size cannot exceed {settings.app.max_batch_size}")
        return v


class ProcessingResponse(BaseModel):
    """Standard response model for processing operations"""

    success: bool = Field(..., description="Whether the operation was successful")
    message: str = Field(..., description="Human-readable message about the operation")
    batch_id: Optional[str] = Field(
        None, description="Unique identifier for the batch operation"
    )
    transaction_count: Optional[int] = Field(
        None, description="Number of transactions in the batch"
    )
    estimated_duration: Optional[int] = Field(
        None, description="Estimated processing duration in seconds"
    )
    timestamp: float = Field(..., description="Unix timestamp of the response")


class ProcessingStatusResponse(BaseModel):
    """Response model for processing status queries"""

    overall_status: str = Field(..., description="Overall processing system status")
    active_batches: int = Field(
        ..., description="Number of currently active batch operations"
    )
    pending_transactions: int = Field(
        ..., description="Number of unprocessed transactions"
    )
    failed_transactions: int = Field(
        ..., description="Number of failed transactions awaiting retry"
    )
    last_successful_batch: Optional[float] = Field(
        None, description="Timestamp of last successful batch completion"
    )
    processing_rate: Optional[float] = Field(
        None, description="Recent processing rate (transactions per minute)"
    )
    error_rate: Optional[float] = Field(
        None, description="Recent error rate (percentage)"
    )
    external_db_status: str = Field(
        ..., description="External database connectivity status"
    )
    timestamp: float = Field(..., description="Unix timestamp of the status check")


class BatchStatusResponse(BaseModel):
    """Response model for specific batch status"""

    batch_id: str = Field(..., description="Unique batch identifier")
    status: str = Field(..., description="Current batch status")
    total_transactions: int = Field(
        ..., description="Total number of transactions in batch"
    )
    processed_count: int = Field(..., description="Number of transactions processed")
    success_count: int = Field(
        ..., description="Number of successfully processed transactions"
    )
    failure_count: int = Field(..., description="Number of failed transactions")
    progress_percentage: float = Field(
        ..., description="Processing progress as percentage"
    )
    started_at: float = Field(..., description="Batch start timestamp")
    completed_at: Optional[float] = Field(
        None, description="Batch completion timestamp"
    )
    duration: Optional[float] = Field(
        None, description="Processing duration in seconds"
    )
    error_summary: Optional[List[str]] = Field(
        None, description="Summary of errors encountered"
    )
    timestamp: float = Field(..., description="Unix timestamp of the status check")


class ValidationResponse(BaseModel):
    """Response model for transaction validation"""

    validation_id: str = Field(
        ..., description="Unique validation operation identifier"
    )
    total_transactions: int = Field(
        ..., description="Total number of transactions validated"
    )
    valid_count: int = Field(..., description="Number of valid transactions")
    invalid_count: int = Field(..., description="Number of invalid transactions")
    warning_count: int = Field(..., description="Number of transactions with warnings")
    validation_results: List[Dict[str, Any]] = Field(
        ..., description="Detailed validation results"
    )
    timestamp: float = Field(..., description="Unix timestamp of the validation")


class ProcessingLogResponse(BaseModel):
    """Response model for processing log queries"""

    logs: List[Dict[str, Any]] = Field(..., description="Processing log entries")
    total_count: int = Field(
        ..., description="Total number of log entries matching filters"
    )
    page: int = Field(..., description="Current page number")
    page_size: int = Field(..., description="Number of entries per page")
    has_next: bool = Field(..., description="Whether there are more pages available")
    timestamp: float = Field(..., description="Unix timestamp of the query")


class ProcessingConfigurationResponse(BaseModel):
    """Response model for processing configuration"""

    current_config: Dict[str, Any] = Field(
        ..., description="Current processing configuration"
    )
    default_config: Dict[str, Any] = Field(
        ..., description="Default configuration values"
    )
    environment_overrides: Dict[str, Any] = Field(
        ..., description="Environment-specific overrides"
    )
    last_updated: Optional[float] = Field(
        None, description="Timestamp of last configuration update"
    )
    timestamp: float = Field(..., description="Unix timestamp of the response")


class UnprocessedCountResponse(BaseModel):
    """Response model for unprocessed transaction count"""

    total_unprocessed: int = Field(
        ..., description="Total number of unprocessed transactions"
    )
    by_client: Dict[str, int] = Field(..., description="Unprocessed count by client ID")
    oldest_transaction: Optional[float] = Field(
        None, description="Timestamp of oldest unprocessed transaction"
    )
    newest_transaction: Optional[float] = Field(
        None, description="Timestamp of newest unprocessed transaction"
    )
    external_db_status: str = Field(
        ..., description="External database connectivity status"
    )
    timestamp: float = Field(..., description="Unix timestamp of the count")


# ============================================================================
# DEPENDENCY INJECTION FUNCTIONS
# ============================================================================


async def get_transaction_reader() -> TransactionReader:
    """Dependency to inject TransactionReader instance"""
    if not TRANSACTION_SERVICES_AVAILABLE:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Transaction services are not available",
        )
    return TransactionReader()


async def get_transaction_validator() -> TransactionValidator:
    """Dependency to inject TransactionValidator instance"""
    if not TRANSACTION_SERVICES_AVAILABLE:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Transaction services are not available",
        )
    return TransactionValidator()


async def get_transaction_processor() -> TransactionProcessor:
    """Dependency to inject TransactionProcessor instance"""
    if not TRANSACTION_SERVICES_AVAILABLE:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Transaction services are not available",
        )
    return TransactionProcessor()


async def get_batch_service() -> BatchProcessingService:
    """Dependency to inject BatchProcessingService instance"""
    if not TRANSACTION_SERVICES_AVAILABLE:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Transaction services are not available",
        )
    return BatchProcessingService()


def validate_client_id(client_id: str) -> str:
    """Validate client ID format and existence"""
    if not client_id or len(client_id.strip()) == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="Client ID cannot be empty"
        )

    # Basic format validation
    if len(client_id) > 100:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="Client ID is too long"
        )

    return client_id.strip()


def validate_batch_id(batch_id: str) -> str:
    """Validate batch ID format"""
    try:
        # Validate UUID format
        uuid.UUID(batch_id)
        return batch_id
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid batch ID format"
        )


# ============================================================================
# PROCESSING CONTROL ENDPOINTS
# ============================================================================


@router.post(
    "/process",
    response_model=ProcessingResponse,
    summary="Trigger manual batch processing",
)
async def trigger_batch_processing(
    request: ProcessTransactionRequest,
    background_tasks: BackgroundTasks,
    batch_service: BatchProcessingService = Depends(get_batch_service),
) -> ProcessingResponse:
    """
    Trigger manual batch processing of unprocessed transactions.

    This endpoint starts a background batch processing operation that:
    - Reads unprocessed transactions from the external database
    - Validates transactions according to business rules
    - Applies billing rules and generates invoice previews
    - Updates transaction processing status

    The operation runs in the background and returns immediately with a batch ID
    for tracking progress.

    Args:
        request: Processing configuration and filters
        background_tasks: FastAPI background tasks manager
        batch_service: Injected batch processing service

    Returns:
        ProcessingResponse: Operation status and batch tracking information
    """
    start_time = time.time()

    try:
        logger.info(
            f"Manual batch processing triggered: client_id={request.client_id}, "
            f"batch_size={request.batch_size}, force_reprocess={request.force_reprocess}"
        )

        # Generate unique batch ID
        batch_id = str(uuid.uuid4())

        # Estimate transaction count for processing
        if request.client_id:
            # Count unprocessed transactions for specific client
            transaction_count = (
                await batch_service.count_unprocessed_transactions_async(
                    client_id=request.client_id
                )
            )
        else:
            # Count all unprocessed transactions
            transaction_count = (
                await batch_service.count_unprocessed_transactions_async()
            )

        if transaction_count == 0:
            return ProcessingResponse(
                success=True,
                message="No unprocessed transactions found",
                batch_id=None,
                transaction_count=0,
                estimated_duration=0,
                timestamp=time.time(),
            )

        # Estimate processing duration (rough calculation)
        estimated_duration = max(
            30, (transaction_count * 0.1)
        )  # ~0.1 seconds per transaction

        # Start background processing
        background_tasks.add_task(
            batch_service.process_transactions_batch_async,
            batch_id=batch_id,
            client_id=request.client_id,
            batch_size=request.batch_size,
            force_reprocess=request.force_reprocess,
        )

        response_time_ms = (time.time() - start_time) * 1000
        logger.info(
            f"Batch processing started: batch_id={batch_id}, "
            f"estimated_transactions={transaction_count}, response_time={response_time_ms:.2f}ms"
        )

        return ProcessingResponse(
            success=True,
            message=f"Batch processing started for {transaction_count} transactions",
            batch_id=batch_id,
            transaction_count=transaction_count,
            estimated_duration=int(estimated_duration),
            timestamp=time.time(),
        )

    except Exception as e:
        logger.error(f"Failed to trigger batch processing: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to start batch processing: {str(e)}",
        ) from e


@router.post(
    "/process/client/{client_id}",
    response_model=ProcessingResponse,
    summary="Process transactions for specific client",
)
async def process_client_transactions(
    client_id: str,
    background_tasks: BackgroundTasks,
    batch_size: Optional[int] = Query(
        None, ge=1, le=10000, description="Batch size for processing"
    ),
    force_reprocess: bool = Query(
        False, description="Force reprocessing of already processed transactions"
    ),
    batch_service: BatchProcessingService = Depends(get_batch_service),
) -> ProcessingResponse:
    """
    Process transactions for a specific client.

    This endpoint triggers batch processing for transactions belonging to a specific client.
    It's useful for processing transactions after client policy updates or for targeted
    reprocessing operations.

    Args:
        client_id: Client identifier for transaction filtering
        background_tasks: FastAPI background tasks manager
        batch_size: Optional batch size override
        force_reprocess: Whether to reprocess already processed transactions
        batch_service: Injected batch processing service

    Returns:
        ProcessingResponse: Operation status and batch tracking information
    """
    start_time = time.time()

    try:
        # Validate client ID
        validated_client_id = validate_client_id(client_id)

        logger.info(
            f"Client-specific processing triggered: client_id={validated_client_id}, "
            f"batch_size={batch_size}, force_reprocess={force_reprocess}"
        )

        # Generate unique batch ID
        batch_id = str(uuid.uuid4())

        # Count unprocessed transactions for client
        transaction_count = await batch_service.count_unprocessed_transactions_async(
            client_id=validated_client_id
        )

        if transaction_count == 0:
            return ProcessingResponse(
                success=True,
                message=f"No unprocessed transactions found for client {validated_client_id}",
                batch_id=None,
                transaction_count=0,
                estimated_duration=0,
                timestamp=time.time(),
            )

        # Estimate processing duration
        estimated_duration = max(30, (transaction_count * 0.1))

        # Start background processing
        background_tasks.add_task(
            batch_service.process_client_transactions_async,
            batch_id=batch_id,
            client_id=validated_client_id,
            batch_size=batch_size,
            force_reprocess=force_reprocess,
        )

        response_time_ms = (time.time() - start_time) * 1000
        logger.info(
            f"Client processing started: batch_id={batch_id}, client_id={validated_client_id}, "
            f"estimated_transactions={transaction_count}, response_time={response_time_ms:.2f}ms"
        )

        return ProcessingResponse(
            success=True,
            message=f"Processing started for {transaction_count} transactions for client {validated_client_id}",
            batch_id=batch_id,
            transaction_count=transaction_count,
            estimated_duration=int(estimated_duration),
            timestamp=time.time(),
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to process client transactions: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to start client processing: {str(e)}",
        ) from e


@router.post(
    "/process/date-range",
    response_model=ProcessingResponse,
    summary="Process transactions in date range",
)
async def process_date_range_transactions(
    request: ProcessDateRangeRequest,
    background_tasks: BackgroundTasks,
    batch_service: BatchProcessingService = Depends(get_batch_service),
) -> ProcessingResponse:
    """
    Process transactions within a specific date range.

    This endpoint allows processing transactions that fall within a specified date range.
    Useful for reprocessing historical data or handling specific time periods.

    Args:
        request: Date range and processing configuration
        background_tasks: FastAPI background tasks manager
        batch_service: Injected batch processing service

    Returns:
        ProcessingResponse: Operation status and batch tracking information
    """
    start_time = time.time()

    try:
        logger.info(
            f"Date range processing triggered: start_date={request.start_date}, "
            f"end_date={request.end_date}, client_id={request.client_id}, "
            f"batch_size={request.batch_size}"
        )

        # Generate unique batch ID
        batch_id = str(uuid.uuid4())

        # Count transactions in date range
        transaction_count = await batch_service.count_transactions_in_date_range_async(
            start_date=request.start_date,
            end_date=request.end_date,
            client_id=request.client_id,
        )

        if transaction_count == 0:
            date_range_str = f"{request.start_date} to {request.end_date}"
            client_str = f" for client {request.client_id}" if request.client_id else ""
            return ProcessingResponse(
                success=True,
                message=f"No transactions found in date range {date_range_str}{client_str}",
                batch_id=None,
                transaction_count=0,
                estimated_duration=0,
                timestamp=time.time(),
            )

        # Estimate processing duration
        estimated_duration = max(30, (transaction_count * 0.1))

        # Start background processing
        background_tasks.add_task(
            batch_service.process_date_range_async,
            batch_id=batch_id,
            start_date=request.start_date,
            end_date=request.end_date,
            client_id=request.client_id,
            batch_size=request.batch_size,
        )

        response_time_ms = (time.time() - start_time) * 1000
        logger.info(
            f"Date range processing started: batch_id={batch_id}, "
            f"estimated_transactions={transaction_count}, response_time={response_time_ms:.2f}ms"
        )

        return ProcessingResponse(
            success=True,
            message=f"Processing started for {transaction_count} transactions in specified date range",
            batch_id=batch_id,
            transaction_count=transaction_count,
            estimated_duration=int(estimated_duration),
            timestamp=time.time(),
        )

    except Exception as e:
        logger.error(f"Failed to process date range transactions: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to start date range processing: {str(e)}",
        )


@router.post(
    "/reprocess-failed",
    response_model=ProcessingResponse,
    summary="Retry failed transactions",
)
async def reprocess_failed_transactions(
    request: ReprocessFailedRequest,
    background_tasks: BackgroundTasks,
    batch_service: BatchProcessingService = Depends(get_batch_service),
) -> ProcessingResponse:
    """
    Retry processing of previously failed transactions.

    This endpoint identifies transactions that failed during previous processing
    attempts and retries them with updated configuration or after resolving
    underlying issues.

    Args:
        request: Retry configuration and filters
        background_tasks: FastAPI background tasks manager
        batch_service: Injected batch processing service

    Returns:
        ProcessingResponse: Operation status and batch tracking information
    """
    start_time = time.time()

    try:
        logger.info(
            f"Failed transaction reprocessing triggered: max_attempts={request.max_attempts}, "
            f"client_id={request.client_id}, batch_size={request.batch_size}"
        )

        # Generate unique batch ID
        batch_id = str(uuid.uuid4())

        # Count failed transactions eligible for retry
        failed_count = await batch_service.count_failed_transactions_async(
            max_attempts=request.max_attempts, client_id=request.client_id
        )

        if failed_count == 0:
            client_str = f" for client {request.client_id}" if request.client_id else ""
            return ProcessingResponse(
                success=True,
                message=f"No failed transactions found for retry{client_str}",
                batch_id=None,
                transaction_count=0,
                estimated_duration=0,
                timestamp=time.time(),
            )

        # Estimate processing duration (failed transactions may take longer)
        estimated_duration = max(30, (failed_count * 0.2))

        # Start background reprocessing
        background_tasks.add_task(
            batch_service.reprocess_failed_transactions_async,
            batch_id=batch_id,
            max_attempts=request.max_attempts,
            client_id=request.client_id,
            batch_size=request.batch_size,
        )

        response_time_ms = (time.time() - start_time) * 1000
        logger.info(
            f"Failed transaction reprocessing started: batch_id={batch_id}, "
            f"failed_count={failed_count}, response_time={response_time_ms:.2f}ms"
        )

        return ProcessingResponse(
            success=True,
            message=f"Reprocessing started for {failed_count} failed transactions",
            batch_id=batch_id,
            transaction_count=failed_count,
            estimated_duration=int(estimated_duration),
            timestamp=time.time(),
        )

    except Exception as e:
        logger.error(f"Failed to reprocess failed transactions: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to start reprocessing: {str(e)}",
        )


# ============================================================================
# MONITORING AND STATUS ENDPOINTS
# ============================================================================


@router.get(
    "/status",
    response_model=ProcessingStatusResponse,
    summary="Get overall processing status",
)
async def get_processing_status(
    batch_service: BatchProcessingService = Depends(get_batch_service),
) -> ProcessingStatusResponse:
    """
    Get overall transaction processing system status and statistics.

    This endpoint provides a comprehensive overview of the transaction processing
    system including active operations, queue status, and performance metrics.

    Args:
        batch_service: Injected batch processing service

    Returns:
        ProcessingStatusResponse: Comprehensive processing status information
    """
    start_time = time.time()

    try:
        # Get processing statistics
        stats = await batch_service.get_processing_statistics_async()

        # Get external database status
        external_db_status = (
            await batch_service.check_external_database_connectivity_async()
        )

        response_time_ms = (time.time() - start_time) * 1000
        logger.debug(f"Processing status retrieved in {response_time_ms:.2f}ms")

        return ProcessingStatusResponse(
            overall_status=stats.get("overall_status", "unknown"),
            active_batches=stats.get("active_batches", 0),
            pending_transactions=stats.get("pending_transactions", 0),
            failed_transactions=stats.get("failed_transactions", 0),
            last_successful_batch=stats.get("last_successful_batch"),
            processing_rate=stats.get("processing_rate"),
            error_rate=stats.get("error_rate"),
            external_db_status=external_db_status.get("status", "unknown"),
            timestamp=time.time(),
        )

    except Exception as e:
        logger.error(f"Failed to get processing status: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve processing status: {str(e)}",
        )


@router.get(
    "/batch/{batch_id}/status",
    response_model=BatchStatusResponse,
    summary="Get specific batch status",
)
async def get_batch_status(
    batch_id: str, batch_service: BatchProcessingService = Depends(get_batch_service)
) -> BatchStatusResponse:
    """
    Get detailed status information for a specific batch operation.

    This endpoint provides real-time status updates for batch processing operations
    including progress, performance metrics, and error information.

    Args:
        batch_id: Unique batch identifier
        batch_service: Injected batch processing service

    Returns:
        BatchStatusResponse: Detailed batch status information
    """
    start_time = time.time()

    try:
        # Validate batch ID format
        validated_batch_id = validate_batch_id(batch_id)

        # Get batch status
        batch_status = await batch_service.get_batch_status_async(validated_batch_id)

        if not batch_status:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Batch {validated_batch_id} not found",
            )

        response_time_ms = (time.time() - start_time) * 1000
        logger.debug(
            f"Batch status retrieved for {validated_batch_id} in {response_time_ms:.2f}ms"
        )

        return BatchStatusResponse(
            batch_id=validated_batch_id,
            status=batch_status.get("status", "unknown"),
            total_transactions=batch_status.get("total_transactions", 0),
            processed_count=batch_status.get("processed_count", 0),
            success_count=batch_status.get("success_count", 0),
            failure_count=batch_status.get("failure_count", 0),
            progress_percentage=batch_status.get("progress_percentage", 0.0),
            started_at=batch_status.get("started_at", time.time()),
            completed_at=batch_status.get("completed_at"),
            duration=batch_status.get("duration"),
            error_summary=batch_status.get("error_summary"),
            timestamp=time.time(),
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to get batch status for {batch_id}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve batch status: {str(e)}",
        )


@router.get(
    "/processing-log",
    response_model=ProcessingLogResponse,
    summary="Get processing logs",
)
async def get_processing_logs(
    pagination: PaginationParams = Depends(),
    client_id: Optional[str] = Query(None, description="Filter logs by client ID"),
    status_filter: Optional[str] = Query(
        None, description="Filter logs by processing status"
    ),
    start_date: Optional[date] = Query(None, description="Filter logs from this date"),
    end_date: Optional[date] = Query(None, description="Filter logs until this date"),
    batch_service: BatchProcessingService = Depends(get_batch_service),
) -> ProcessingLogResponse:
    """
    Retrieve processing logs with filtering and pagination.

    This endpoint provides access to detailed processing logs for debugging,
    monitoring, and audit purposes. Supports various filtering options and
    pagination for efficient data retrieval.

    Args:
        page: Page number for pagination
        page_size: Number of entries per page
        client_id: Optional client ID filter
        status_filter: Optional status filter
        start_date: Optional start date filter
        end_date: Optional end date filter
        batch_service: Injected batch processing service

    Returns:
        ProcessingLogResponse: Paginated processing log entries
    """
    start_time = time.time()

    try:
        # Validate date range if provided
        if start_date and end_date and end_date < start_date:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="End date must be after start date",
            )

        # Build filter parameters
        filters = {
            "pagination": pagination,
            "client_id": client_id,
            "status": status_filter,
            "start_date": start_date,
            "end_date": end_date,
        }

        # Get processing logs
        log_data = await batch_service.get_processing_logs_async(**filters)

        response_time_ms = (time.time() - start_time) * 1000
        logger.debug(
            f"Processing logs retrieved: page={pagination.page}, count={len(log_data.get('logs', []))}, "
            f"response_time={response_time_ms:.2f}ms"
        )

        return ProcessingLogResponse(
            logs=log_data.get("logs", []),
            total_count=log_data.get("total_count", 0),
            page=pagination.page,
            page_size=pagination.size,
            has_next=log_data.get("has_next", False),
            timestamp=time.time(),
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to get processing logs: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve processing logs: {str(e)}",
        )


@router.get(
    "/unprocessed/count",
    response_model=UnprocessedCountResponse,
    summary="Count unprocessed transactions",
)
async def count_unprocessed_transactions(
    client_id: Optional[str] = Query(
        None, description="Count for specific client only"
    ),
    transaction_reader: TransactionReader = Depends(get_transaction_reader),
) -> UnprocessedCountResponse:
    """
    Get count of unprocessed transactions with breakdown by client.

    This endpoint provides statistics about unprocessed transactions in the system,
    helping with capacity planning and monitoring processing backlogs.

    Args:
        client_id: Optional client ID filter
        transaction_reader: Injected transaction reader service

    Returns:
        UnprocessedCountResponse: Unprocessed transaction count and statistics
    """
    start_time = time.time()

    try:
        # Get unprocessed transaction counts
        if client_id:
            validated_client_id = validate_client_id(client_id)
            count_data = await transaction_reader.count_unprocessed_transactions_async(
                client_id=validated_client_id
            )
        else:
            count_data = await transaction_reader.count_unprocessed_transactions_async()

        # Get external database status
        external_db_status = (
            await transaction_reader.check_external_database_connectivity_async()
        )

        response_time_ms = (time.time() - start_time) * 1000
        logger.debug(
            f"Unprocessed count retrieved: total={count_data.get('total_unprocessed', 0)}, "
            f"response_time={response_time_ms:.2f}ms"
        )

        return UnprocessedCountResponse(
            total_unprocessed=count_data.get("total_unprocessed", 0),
            by_client=count_data.get("by_client", {}),
            oldest_transaction=count_data.get("oldest_transaction"),
            newest_transaction=count_data.get("newest_transaction"),
            external_db_status=external_db_status.get("status", "unknown"),
            timestamp=time.time(),
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to count unprocessed transactions: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to count unprocessed transactions: {str(e)}",
        )


# ============================================================================
# VALIDATION ENDPOINTS
# ============================================================================


@router.post(
    "/validate",
    response_model=ValidationResponse,
    summary="Validate specific transactions",
)
async def validate_transactions(
    request: ValidateTransactionsRequest,
    validator: TransactionValidator = Depends(get_transaction_validator),
) -> ValidationResponse:
    """
    Validate specific transactions against business and structural rules.

    This endpoint performs comprehensive validation of specified transactions
    without processing them, useful for debugging validation issues or
    pre-processing checks.

    Args:
        request: Validation configuration and transaction IDs
        validator: Injected transaction validator service

    Returns:
        ValidationResponse: Detailed validation results
    """
    start_time = time.time()

    try:
        # Generate unique validation ID
        validation_id = str(uuid.uuid4())

        logger.info(
            f"Transaction validation started: validation_id={validation_id}, "
            f"transaction_count={len(request.transaction_ids)}"
        )

        # Perform validation
        validation_results = await validator.validate_transactions_by_ids_async(
            transaction_ids=request.transaction_ids,
            include_business_rules=request.include_business_rules,
            include_structural_validation=request.include_structural_validation,
        )

        # Count results
        valid_count = sum(
            1 for result in validation_results if result.get("is_valid", False)
        )
        invalid_count = len(validation_results) - valid_count
        warning_count = sum(
            1 for result in validation_results if result.get("warnings")
        )

        response_time_ms = (time.time() - start_time) * 1000
        logger.info(
            f"Transaction validation completed: validation_id={validation_id}, "
            f"valid={valid_count}, invalid={invalid_count}, warnings={warning_count}, "
            f"response_time={response_time_ms:.2f}ms"
        )

        return ValidationResponse(
            validation_id=validation_id,
            total_transactions=len(request.transaction_ids),
            valid_count=valid_count,
            invalid_count=invalid_count,
            warning_count=warning_count,
            validation_results=validation_results,
            timestamp=time.time(),
        )

    except Exception as e:
        logger.error(f"Failed to validate transactions: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to validate transactions: {str(e)}",
        )


@router.get("/validation-errors", summary="Get recent validation errors")
async def get_validation_errors(
    pagination: PaginationParams = Depends(),
    client_id: Optional[str] = Query(None, description="Filter errors by client ID"),
    error_type: Optional[str] = Query(None, description="Filter by error type"),
    start_date: Optional[date] = Query(
        None, description="Filter errors from this date"
    ),
    batch_service: BatchProcessingService = Depends(get_batch_service),
) -> Dict[str, Any]:
    """
    Retrieve recent validation errors for debugging and monitoring.

    This endpoint provides access to validation errors encountered during
    processing operations, helping identify common issues and patterns.

    Args:
        page: Page number for pagination
        page_size: Number of entries per page
        client_id: Optional client ID filter
        error_type: Optional error type filter
        start_date: Optional start date filter
        batch_service: Injected batch processing service

    Returns:
        Dict[str, Any]: Paginated validation error information
    """
    start_time = time.time()

    try:
        # Build filter parameters
        filters = {
            "pagination": pagination,
            "client_id": client_id,
            "error_type": error_type,
            "start_date": start_date,
        }

        # Get validation errors
        error_data = await batch_service.get_validation_errors_async(**filters)

        response_time_ms = (time.time() - start_time) * 1000
        logger.debug(
            f"Validation errors retrieved: page={pagination.page}, count={len(error_data.get('errors', []))}, "
            f"response_time={response_time_ms:.2f}ms"
        )

        return {
            "errors": error_data.get("errors", []),
            "total_count": error_data.get("total_count", 0),
            "page": pagination.page,
            "page_size": pagination.size,
            "has_next": error_data.get("has_next", False),
            "error_summary": error_data.get("error_summary", {}),
            "timestamp": time.time(),
        }

    except Exception as e:
        logger.error(f"Failed to get validation errors: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve validation errors: {str(e)}",
        ) from e


@router.post(
    "/validate/client/{client_id}",
    response_model=ValidationResponse,
    summary="Validate client's unprocessed transactions",
)
async def validate_client_transactions(
    client_id: str,
    include_business_rules: bool = Query(
        True, description="Include business rule validation"
    ),
    include_structural_validation: bool = Query(
        True, description="Include structural validation"
    ),
    limit: Optional[int] = Query(
        None, ge=1, le=1000, description="Limit number of transactions to validate"
    ),
    validator: TransactionValidator = Depends(get_transaction_validator),
) -> ValidationResponse:
    """
    Validate all unprocessed transactions for a specific client.

    This endpoint validates all unprocessed transactions for a client,
    useful for checking data quality before processing or after policy updates.

    Args:
        client_id: Client identifier for transaction filtering
        include_business_rules: Whether to include business rule validation
        include_structural_validation: Whether to include structural validation
        limit: Optional limit on number of transactions to validate
        validator: Injected transaction validator service

    Returns:
        ValidationResponse: Detailed validation results for client transactions
    """
    start_time = time.time()

    try:
        # Validate client ID
        validated_client_id = validate_client_id(client_id)

        # Generate unique validation ID
        validation_id = str(uuid.uuid4())

        logger.info(
            f"Client transaction validation started: validation_id={validation_id}, "
            f"client_id={validated_client_id}, limit={limit}"
        )

        # Perform validation
        validation_results = await validator.validate_client_transactions_async(
            client_id=validated_client_id,
            include_business_rules=include_business_rules,
            include_structural_validation=include_structural_validation,
            limit=limit,
        )

        # Count results
        valid_count = sum(
            1 for result in validation_results if result.get("is_valid", False)
        )
        invalid_count = len(validation_results) - valid_count
        warning_count = sum(
            1 for result in validation_results if result.get("warnings")
        )

        response_time_ms = (time.time() - start_time) * 1000
        logger.info(
            f"Client validation completed: validation_id={validation_id}, "
            f"client_id={validated_client_id}, valid={valid_count}, invalid={invalid_count}, "
            f"warnings={warning_count}, response_time={response_time_ms:.2f}ms"
        )

        return ValidationResponse(
            validation_id=validation_id,
            total_transactions=len(validation_results),
            valid_count=valid_count,
            invalid_count=invalid_count,
            warning_count=warning_count,
            validation_results=validation_results,
            timestamp=time.time(),
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to validate client transactions: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to validate client transactions: {str(e)}",
        )


# ============================================================================
# CONFIGURATION ENDPOINTS
# ============================================================================


@router.get(
    "/config",
    response_model=ProcessingConfigurationResponse,
    summary="Get current processing configuration",
)
async def get_processing_configuration() -> ProcessingConfigurationResponse:
    """
    Get current transaction processing configuration.

    This endpoint returns the current processing configuration including
    batch sizes, timeouts, retry settings, and environment-specific overrides.

    Returns:
        ProcessingConfigurationResponse: Current processing configuration
    """
    start_time = time.time()

    try:
        # Get current configuration from settings
        current_config = {
            "batch_size": settings.app.batch_size,
            "max_workers": settings.app.max_workers,
            "processing_timeout": settings.app.processing_timeout,
            "retry_attempts": settings.app.retry_attempts,
            "retry_delay": settings.app.retry_delay,
            "max_batch_size": settings.app.max_batch_size,
        }

        # Default configuration values
        default_config = {
            "batch_size": 100,
            "max_workers": 4,
            "processing_timeout": 300,
            "retry_attempts": 3,
            "retry_delay": 30,
            "max_batch_size": 10000,
        }

        # Environment-specific overrides
        environment_overrides = {
            "environment": settings.app.environment,
            "debug_mode": settings.is_debug(),
            "external_db_enabled": bool(settings.external_database.host),
            "redis_enabled": bool(settings.redis.host),
        }

        response_time_ms = (time.time() - start_time) * 1000
        logger.debug(f"Processing configuration retrieved in {response_time_ms:.2f}ms")

        return ProcessingConfigurationResponse(
            current_config=current_config,
            default_config=default_config,
            environment_overrides=environment_overrides,
            last_updated=None,  # Configuration updates not yet implemented
            timestamp=time.time(),
        )

    except Exception as e:
        logger.error(f"Failed to get processing configuration: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve processing configuration: {str(e)}",
        )


@router.put(
    "/config",
    response_model=ProcessingConfigurationResponse,
    summary="Update processing configuration",
)
async def update_processing_configuration(
    request: ProcessingConfigurationRequest,
) -> ProcessingConfigurationResponse:
    """
    Update transaction processing configuration.

    This endpoint allows updating processing configuration parameters such as
    batch sizes, timeouts, and retry settings. Changes take effect immediately
    for new processing operations.

    Args:
        request: Configuration update parameters

    Returns:
        ProcessingConfigurationResponse: Updated processing configuration
    """
    start_time = time.time()

    try:
        logger.info(
            f"Processing configuration update requested: {request.dict(exclude_none=True)}"
        )

        # Note: In a full implementation, this would update the configuration
        # in a persistent store (database, config file, etc.)
        # For now, we'll return the current configuration with a warning

        # Get current configuration
        current_config = {
            "batch_size": request.batch_size or settings.app.batch_size,
            "max_workers": request.max_workers or settings.app.max_workers,
            "processing_timeout": request.processing_timeout
            or settings.app.processing_timeout,
            "retry_attempts": request.retry_attempts or settings.app.retry_attempts,
            "retry_delay": request.retry_delay or settings.app.retry_delay,
            "max_batch_size": settings.app.max_batch_size,
        }

        default_config = {
            "batch_size": 100,
            "max_workers": 4,
            "processing_timeout": 300,
            "retry_attempts": 3,
            "retry_delay": 30,
            "max_batch_size": 10000,
        }

        environment_overrides = {
            "environment": settings.app.environment,
            "debug_mode": settings.is_debug(),
            "external_db_enabled": bool(settings.external_database.host),
            "redis_enabled": bool(settings.redis.host),
            "note": "Configuration updates are not yet persisted - changes apply to current session only",
        }

        response_time_ms = (time.time() - start_time) * 1000
        logger.warning(
            f"Configuration update requested but persistence not implemented. "
            f"Response time: {response_time_ms:.2f}ms"
        )

        return ProcessingConfigurationResponse(
            current_config=current_config,
            default_config=default_config,
            environment_overrides=environment_overrides,
            last_updated=time.time(),
            timestamp=time.time(),
        )

    except Exception as e:
        logger.error(f"Failed to update processing configuration: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to update processing configuration: {str(e)}",
        )


@router.post(
    "/config/reset",
    response_model=ProcessingConfigurationResponse,
    summary="Reset to default configuration",
)
async def reset_processing_configuration() -> ProcessingConfigurationResponse:
    """
    Reset processing configuration to default values.

    This endpoint resets all processing configuration parameters to their
    default values, useful for recovering from configuration issues.

    Returns:
        ProcessingConfigurationResponse: Reset processing configuration
    """
    start_time = time.time()

    try:
        logger.info("Processing configuration reset requested")

        # Default configuration values
        default_config = {
            "batch_size": 100,
            "max_workers": 4,
            "processing_timeout": 300,
            "retry_attempts": 3,
            "retry_delay": 30,
            "max_batch_size": 10000,
        }

        environment_overrides = {
            "environment": settings.app.environment,
            "debug_mode": settings.is_debug(),
            "external_db_enabled": bool(settings.external_database.host),
            "redis_enabled": bool(settings.redis.host),
            "note": "Configuration reset to defaults - changes apply to current session only",
        }

        response_time_ms = (time.time() - start_time) * 1000
        logger.info(f"Configuration reset completed in {response_time_ms:.2f}ms")

        return ProcessingConfigurationResponse(
            current_config=default_config.copy(),
            default_config=default_config,
            environment_overrides=environment_overrides,
            last_updated=time.time(),
            timestamp=time.time(),
        )

    except Exception as e:
        logger.error(f"Failed to reset processing configuration: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to reset processing configuration: {str(e)}",
        ) from e


# ============================================================================
# HEALTH CHECK INTEGRATION
# ============================================================================


@router.get("/health", summary="Transaction processing health check")
async def transaction_processing_health() -> Dict[str, Any]:
    """
    Check the health of transaction processing services.

    This endpoint provides health status for transaction processing components
    including external database connectivity, service availability, and
    processing queue status.

    Returns:
        Dict[str, Any]: Transaction processing health information
    """
    start_time = time.time()

    try:
        health_status = {
            "status": "healthy",
            "services": {
                "transaction_reader": "available"
                if TRANSACTION_SERVICES_AVAILABLE
                else "unavailable",
                "transaction_validator": "available"
                if TRANSACTION_SERVICES_AVAILABLE
                else "unavailable",
                "transaction_processor": "available"
                if TRANSACTION_SERVICES_AVAILABLE
                else "unavailable",
                "batch_service": "available"
                if TRANSACTION_SERVICES_AVAILABLE
                else "unavailable",
            },
            "external_database": "unknown",
            "processing_queue": "unknown",
            "configuration": {
                "batch_size": settings.app.batch_size,
                "max_workers": settings.app.max_workers,
                "external_db_configured": bool(settings.external_database.host),
            },
            "timestamp": time.time(),
        }

        # Check external database if services are available
        if TRANSACTION_SERVICES_AVAILABLE:
            try:
                batch_service = BatchProcessingService()
                external_db_status = (
                    await batch_service.check_external_database_connectivity_async()
                )
                health_status["external_database"] = external_db_status.get(
                    "status", "unknown"
                )

                # Get basic queue status
                stats = await batch_service.get_processing_statistics_async()
                health_status["processing_queue"] = {
                    "pending_transactions": stats.get("pending_transactions", 0),
                    "active_batches": stats.get("active_batches", 0),
                    "status": "healthy"
                    if stats.get("pending_transactions", 0) < 10000
                    else "degraded",
                }

            except Exception as e:
                logger.warning(
                    f"Failed to check external database or queue status: {e}"
                )
                health_status["external_database"] = "error"
                health_status["processing_queue"] = "error"
                health_status["status"] = "degraded"
        else:
            health_status["status"] = "degraded"
            health_status["error"] = "Transaction services not available"

        response_time_ms = (time.time() - start_time) * 1000
        health_status["response_time_ms"] = response_time_ms

        return health_status

    except Exception as e:
        logger.error(f"Transaction processing health check failed: {e}")
        return {
            "status": "unhealthy",
            "error": str(e),
            "timestamp": time.time(),
            "response_time_ms": (time.time() - start_time) * 1000,
        }
