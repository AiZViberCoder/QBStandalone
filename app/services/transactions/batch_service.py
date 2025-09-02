"""
High-level batch processing service for transaction processing operations.

This module provides convenient interfaces for different batch processing scenarios,
including automatic scheduling, resource management, error recovery, and performance
optimization for transaction processing workflows.
"""

import asyncio
import json
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from typing import Any, Callable, Dict, List, Optional

import structlog
from fastapi import BackgroundTasks

from app.config.settings import settings
from app.database.connection import (
    get_async_external_session,
    get_async_local_session,
    get_redis_client,
)

# Configure structured logging
logger = structlog.get_logger(__name__)


class BatchStatus(Enum):
    """Batch processing status enumeration"""

    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"
    RETRYING = "retrying"


class ProcessingPriority(Enum):
    """Processing priority levels"""

    LOW = "low"
    NORMAL = "normal"
    HIGH = "high"
    URGENT = "urgent"


@dataclass
class BatchConfiguration:
    """Configuration for batch processing operations"""

    batch_size: int = field(default_factory=lambda: settings.app.batch_size)
    max_workers: int = field(default_factory=lambda: settings.app.max_workers)
    timeout: int = field(default_factory=lambda: settings.app.processing_timeout)
    retry_attempts: int = field(default=3)
    retry_delay: float = field(default=1.0)
    exponential_backoff: bool = field(default=True)
    priority: ProcessingPriority = field(default=ProcessingPriority.NORMAL)
    enable_metrics: bool = field(default=True)
    memory_limit_mb: Optional[int] = field(default=None)


@dataclass
class BatchProgress:
    """Batch processing progress tracking"""

    batch_id: str
    total_transactions: int
    processed_count: int = 0
    success_count: int = 0
    failure_count: int = 0
    current_status: BatchStatus = BatchStatus.PENDING
    start_time: Optional[datetime] = None
    end_time: Optional[datetime] = None
    error_message: Optional[str] = None
    processing_rate: float = 0.0  # transactions per second
    estimated_completion: Optional[datetime] = None

    @property
    def progress_percentage(self) -> float:
        """Calculate progress percentage"""
        if self.total_transactions == 0:
            return 0.0
        return (self.processed_count / self.total_transactions) * 100.0

    @property
    def duration_seconds(self) -> float:
        """Calculate processing duration in seconds"""
        if not self.start_time:
            return 0.0
        end_time = self.end_time or datetime.utcnow()
        return (end_time - self.start_time).total_seconds()

    def update_rate(self):
        """Update processing rate calculation"""
        duration = self.duration_seconds
        if duration > 0:
            self.processing_rate = self.processed_count / duration

            # Estimate completion time
            if (
                self.processing_rate > 0
                and self.processed_count < self.total_transactions
            ):
                remaining = self.total_transactions - self.processed_count
                remaining_seconds = remaining / self.processing_rate
                self.estimated_completion = datetime.utcnow() + timedelta(
                    seconds=remaining_seconds
                )


@dataclass
class BatchStatistics:
    """Overall batch processing statistics"""

    total_batches_processed: int = 0
    total_transactions_processed: int = 0
    total_success_count: int = 0
    total_failure_count: int = 0
    average_processing_rate: float = 0.0
    average_batch_duration: float = 0.0
    peak_memory_usage_mb: float = 0.0
    last_processing_time: Optional[datetime] = None
    uptime_seconds: float = 0.0

    @property
    def success_rate(self) -> float:
        """Calculate overall success rate"""
        if self.total_transactions_processed == 0:
            return 0.0
        return (self.total_success_count / self.total_transactions_processed) * 100.0

    @property
    def failure_rate(self) -> float:
        """Calculate overall failure rate"""
        return 100.0 - self.success_rate


class BatchProcessingService:
    """
    High-level batch processing service for transaction processing operations.

    Provides convenient interfaces for different batch processing scenarios,
    resource management, error recovery, and performance optimization.
    """

    def __init__(self, config: Optional[BatchConfiguration] = None):
        """Initialize the batch processing service"""
        self.config = config or BatchConfiguration()
        self.active_batches: Dict[str, BatchProgress] = {}
        self.statistics = BatchStatistics()
        self.shutdown_event = asyncio.Event()
        self.background_tasks: List[asyncio.Task] = []
        self.redis_client = None
        self.startup_time = datetime.utcnow()

        # Processing queues for different priorities
        self.priority_queues: Dict[ProcessingPriority, asyncio.Queue] = {
            priority: asyncio.Queue() for priority in ProcessingPriority
        }

        # Semaphore for controlling concurrent batch processing
        self.processing_semaphore = asyncio.Semaphore(self.config.max_workers)

        logger.info(
            "BatchProcessingService initialized",
            config=self.config,
            max_workers=self.config.max_workers,
            batch_size=self.config.batch_size,
        )

    async def initialize(self):
        """Initialize the batch processing service"""
        try:
            # Initialize Redis client for batch tracking
            self.redis_client = get_redis_client()

            # Start background workers
            await self._start_background_workers()

            # Start periodic cleanup task
            cleanup_task = asyncio.create_task(self._periodic_cleanup())
            self.background_tasks.append(cleanup_task)

            # Start metrics collection task
            if self.config.enable_metrics:
                metrics_task = asyncio.create_task(self._collect_metrics())
                self.background_tasks.append(metrics_task)

            logger.info("BatchProcessingService initialized successfully")

        except Exception as e:
            logger.error(
                "Failed to initialize BatchProcessingService",
                error=str(e),
                exc_info=True,
            )
            raise

    async def shutdown(self):
        """Gracefully shutdown the batch processing service"""
        logger.info("Shutting down BatchProcessingService...")

        # Signal shutdown to all workers
        self.shutdown_event.set()

        # Cancel all running batches
        for batch_id in list(self.active_batches.keys()):
            await self.cancel_batch_processing(batch_id)

        # Cancel background tasks
        for task in self.background_tasks:
            if not task.done():
                task.cancel()
                try:
                    await task
                except asyncio.CancelledError:
                    pass

        # Clear active batches
        self.active_batches.clear()

        logger.info("BatchProcessingService shutdown completed")

    async def process_all_unprocessed_async(
        self,
        priority: ProcessingPriority = ProcessingPriority.NORMAL,
        config: Optional[BatchConfiguration] = None,
    ) -> str:
        """
        Process all unprocessed transactions across all clients.

        Args:
            priority: Processing priority level
            config: Optional batch configuration override

        Returns:
            Batch ID for tracking progress
        """
        batch_id = self._generate_batch_id("all_unprocessed")
        batch_config = config or self.config

        logger.info(
            "Starting batch processing for all unprocessed transactions",
            batch_id=batch_id,
            priority=priority.value,
            config=batch_config,
        )

        try:
            # Count total unprocessed transactions
            total_count = await self._count_unprocessed_transactions()

            # Create batch progress tracker
            progress = BatchProgress(
                batch_id=batch_id,
                total_transactions=total_count,
                current_status=BatchStatus.PENDING,
            )
            self.active_batches[batch_id] = progress

            # Queue the batch for processing
            await self._queue_batch_processing(
                batch_id=batch_id,
                processing_func=self._process_all_unprocessed_impl,
                priority=priority,
                config=batch_config,
            )

            return batch_id

        except Exception as e:
            logger.error(
                "Failed to start batch processing for all unprocessed transactions",
                batch_id=batch_id,
                error=str(e),
                exc_info=True,
            )
            if batch_id in self.active_batches:
                self.active_batches[batch_id].current_status = BatchStatus.FAILED
                self.active_batches[batch_id].error_message = str(e)
            raise

    async def process_client_transactions_async(
        self,
        client_id: str,
        priority: ProcessingPriority = ProcessingPriority.NORMAL,
        config: Optional[BatchConfiguration] = None,
    ) -> str:
        """
        Process transactions for a specific client.

        Args:
            client_id: Client identifier
            priority: Processing priority level
            config: Optional batch configuration override

        Returns:
            Batch ID for tracking progress
        """
        batch_id = self._generate_batch_id(f"client_{client_id}")
        batch_config = config or self.config

        logger.info(
            "Starting batch processing for client transactions",
            batch_id=batch_id,
            client_id=client_id,
            priority=priority.value,
            config=batch_config,
        )

        try:
            # Count unprocessed transactions for client
            total_count = await self._count_unprocessed_transactions(
                client_id=client_id
            )

            # Create batch progress tracker
            progress = BatchProgress(
                batch_id=batch_id,
                total_transactions=total_count,
                current_status=BatchStatus.PENDING,
            )
            self.active_batches[batch_id] = progress

            # Queue the batch for processing
            await self._queue_batch_processing(
                batch_id=batch_id,
                processing_func=lambda: self._process_client_transactions_impl(
                    client_id
                ),
                priority=priority,
                config=batch_config,
            )

            return batch_id

        except Exception as e:
            logger.error(
                "Failed to start batch processing for client transactions",
                batch_id=batch_id,
                client_id=client_id,
                error=str(e),
                exc_info=True,
            )
            if batch_id in self.active_batches:
                self.active_batches[batch_id].current_status = BatchStatus.FAILED
                self.active_batches[batch_id].error_message = str(e)
            raise

    async def process_date_range_async(
        self,
        start_date: datetime,
        end_date: datetime,
        client_id: Optional[str] = None,
        priority: ProcessingPriority = ProcessingPriority.NORMAL,
        config: Optional[BatchConfiguration] = None,
    ) -> str:
        """
        Process transactions in a specific date range.

        Args:
            start_date: Start date for transaction range
            end_date: End date for transaction range
            client_id: Optional client filter
            priority: Processing priority level
            config: Optional batch configuration override

        Returns:
            Batch ID for tracking progress
        """
        batch_id = self._generate_batch_id(
            f"date_range_{start_date.date()}_{end_date.date()}"
        )
        batch_config = config or self.config

        logger.info(
            "Starting batch processing for date range",
            batch_id=batch_id,
            start_date=start_date.isoformat(),
            end_date=end_date.isoformat(),
            client_id=client_id,
            priority=priority.value,
            config=batch_config,
        )

        try:
            # Count transactions in date range
            total_count = await self._count_transactions_in_date_range(
                start_date=start_date, end_date=end_date, client_id=client_id
            )

            # Create batch progress tracker
            progress = BatchProgress(
                batch_id=batch_id,
                total_transactions=total_count,
                current_status=BatchStatus.PENDING,
            )
            self.active_batches[batch_id] = progress

            # Queue the batch for processing
            await self._queue_batch_processing(
                batch_id=batch_id,
                processing_func=lambda: self._process_date_range_impl(
                    start_date, end_date, client_id
                ),
                priority=priority,
                config=batch_config,
            )

            return batch_id

        except Exception as e:
            logger.error(
                "Failed to start batch processing for date range",
                batch_id=batch_id,
                start_date=start_date.isoformat(),
                end_date=end_date.isoformat(),
                client_id=client_id,
                error=str(e),
                exc_info=True,
            )
            if batch_id in self.active_batches:
                self.active_batches[batch_id].current_status = BatchStatus.FAILED
                self.active_batches[batch_id].error_message = str(e)
            raise

    async def reprocess_failed_transactions_async(
        self,
        max_attempts: int = 3,
        priority: ProcessingPriority = ProcessingPriority.HIGH,
        config: Optional[BatchConfiguration] = None,
    ) -> str:
        """
        Retry processing of failed transactions.

        Args:
            max_attempts: Maximum retry attempts for failed transactions
            priority: Processing priority level
            config: Optional batch configuration override

        Returns:
            Batch ID for tracking progress
        """
        batch_id = self._generate_batch_id("reprocess_failed")
        batch_config = config or self.config

        logger.info(
            "Starting reprocessing of failed transactions",
            batch_id=batch_id,
            max_attempts=max_attempts,
            priority=priority.value,
            config=batch_config,
        )

        try:
            # Count failed transactions eligible for retry
            total_count = await self._count_failed_transactions(
                max_attempts=max_attempts
            )

            # Create batch progress tracker
            progress = BatchProgress(
                batch_id=batch_id,
                total_transactions=total_count,
                current_status=BatchStatus.PENDING,
            )
            self.active_batches[batch_id] = progress

            # Queue the batch for processing
            await self._queue_batch_processing(
                batch_id=batch_id,
                processing_func=lambda: self._reprocess_failed_transactions_impl(
                    max_attempts
                ),
                priority=priority,
                config=batch_config,
            )

            return batch_id

        except Exception as e:
            logger.error(
                "Failed to start reprocessing of failed transactions",
                batch_id=batch_id,
                max_attempts=max_attempts,
                error=str(e),
                exc_info=True,
            )
            if batch_id in self.active_batches:
                self.active_batches[batch_id].current_status = BatchStatus.FAILED
                self.active_batches[batch_id].error_message = str(e)
            raise

    def schedule_batch_processing(
        self,
        background_tasks: BackgroundTasks,
        interval_minutes: int = 15,
        priority: ProcessingPriority = ProcessingPriority.NORMAL,
    ):
        """
        Schedule periodic batch processing using FastAPI background tasks.

        Args:
            background_tasks: FastAPI BackgroundTasks instance
            interval_minutes: Processing interval in minutes
            priority: Processing priority level
        """
        logger.info(
            "Scheduling periodic batch processing",
            interval_minutes=interval_minutes,
            priority=priority.value,
        )

        background_tasks.add_task(
            self._periodic_batch_processing, interval_minutes, priority
        )

    async def get_batch_status(self, batch_id: str) -> Optional[BatchProgress]:
        """
        Get the status of a specific batch.

        Args:
            batch_id: Batch identifier

        Returns:
            Batch progress information or None if not found
        """
        progress = self.active_batches.get(batch_id)

        if progress:
            # Update processing rate
            progress.update_rate()

            # Store in Redis for persistence
            if self.redis_client:
                try:
                    await self._store_batch_progress(batch_id, progress)
                except Exception as e:
                    logger.warning(f"Failed to store batch progress in Redis: {e}")

        return progress

    async def cancel_batch_processing(self, batch_id: str) -> bool:
        """
        Cancel a running batch processing operation.

        Args:
            batch_id: Batch identifier

        Returns:
            True if cancelled successfully, False otherwise
        """
        progress = self.active_batches.get(batch_id)

        if not progress:
            logger.warning(f"Batch {batch_id} not found for cancellation")
            return False

        if progress.current_status not in [
            BatchStatus.PENDING,
            BatchStatus.RUNNING,
            BatchStatus.RETRYING,
        ]:
            logger.warning(
                f"Batch {batch_id} cannot be cancelled (status: {progress.current_status.value})"
            )
            return False

        try:
            # Update status
            progress.current_status = BatchStatus.CANCELLED
            progress.end_time = datetime.utcnow()
            progress.error_message = "Cancelled by user request"

            # Store final status
            if self.redis_client:
                await self._store_batch_progress(batch_id, progress)

            logger.info(f"Batch {batch_id} cancelled successfully")
            return True

        except Exception as e:
            logger.error(f"Failed to cancel batch {batch_id}: {e}", exc_info=True)
            return False

    async def get_processing_statistics(self) -> BatchStatistics:
        """
        Get overall processing statistics.

        Returns:
            Comprehensive processing statistics
        """
        # Update uptime
        self.statistics.uptime_seconds = (
            datetime.utcnow() - self.startup_time
        ).total_seconds()

        # Calculate averages
        if self.statistics.total_batches_processed > 0:
            total_duration = sum(
                progress.duration_seconds
                for progress in self.active_batches.values()
                if progress.current_status == BatchStatus.COMPLETED
            )
            self.statistics.average_batch_duration = (
                total_duration / self.statistics.total_batches_processed
            )

            if self.statistics.uptime_seconds > 0:
                self.statistics.average_processing_rate = (
                    self.statistics.total_transactions_processed
                    / self.statistics.uptime_seconds
                )

        return self.statistics

    # Private implementation methods

    def _generate_batch_id(self, prefix: str) -> str:
        """Generate a unique batch ID"""
        timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
        unique_id = str(uuid.uuid4())[:8]
        return f"{prefix}_{timestamp}_{unique_id}"

    async def _start_background_workers(self):
        """Start background worker tasks for each priority level"""
        for priority in ProcessingPriority:
            worker_task = asyncio.create_task(
                self._priority_worker(priority), name=f"batch_worker_{priority.value}"
            )
            self.background_tasks.append(worker_task)

        logger.info(f"Started {len(ProcessingPriority)} background workers")

    async def _priority_worker(self, priority: ProcessingPriority):
        """Background worker for processing batches of a specific priority"""
        queue = self.priority_queues[priority]

        logger.info(f"Priority worker started for {priority.value} priority")

        while not self.shutdown_event.is_set():
            try:
                # Wait for batch processing request
                batch_request = await asyncio.wait_for(queue.get(), timeout=1.0)

                # Acquire semaphore for concurrency control
                async with self.processing_semaphore:
                    await self._execute_batch_processing(batch_request)

                queue.task_done()

            except asyncio.TimeoutError:
                # No work available, continue
                continue
            except Exception as e:
                logger.error(
                    f"Error in priority worker for {priority.value}",
                    error=str(e),
                    exc_info=True,
                )

        logger.info(f"Priority worker stopped for {priority.value} priority")

    async def _queue_batch_processing(
        self,
        batch_id: str,
        processing_func: Callable,
        priority: ProcessingPriority,
        config: BatchConfiguration,
    ):
        """Queue a batch processing request"""
        batch_request = {
            "batch_id": batch_id,
            "processing_func": processing_func,
            "config": config,
            "queued_at": datetime.utcnow(),
        }

        queue = self.priority_queues[priority]
        await queue.put(batch_request)

        logger.info(
            "Batch processing queued",
            batch_id=batch_id,
            priority=priority.value,
            queue_size=queue.qsize(),
        )

    async def _execute_batch_processing(self, batch_request: Dict[str, Any]):
        """Execute a batch processing request"""
        batch_id = batch_request["batch_id"]
        processing_func = batch_request["processing_func"]
        config = batch_request["config"]

        progress = self.active_batches.get(batch_id)
        if not progress:
            logger.error(f"Batch progress not found for {batch_id}")
            return

        try:
            # Update status to running
            progress.current_status = BatchStatus.RUNNING
            progress.start_time = datetime.utcnow()

            logger.info("Starting batch processing execution", batch_id=batch_id)

            # Execute the processing function with timeout
            await asyncio.wait_for(processing_func(), timeout=config.timeout)

            # Update status to completed
            progress.current_status = BatchStatus.COMPLETED
            progress.end_time = datetime.utcnow()
            progress.update_rate()

            # Update statistics
            self.statistics.total_batches_processed += 1
            self.statistics.total_transactions_processed += progress.processed_count
            self.statistics.total_success_count += progress.success_count
            self.statistics.total_failure_count += progress.failure_count
            self.statistics.last_processing_time = datetime.utcnow()

            logger.info(
                "Batch processing completed successfully",
                batch_id=batch_id,
                processed_count=progress.processed_count,
                success_count=progress.success_count,
                failure_count=progress.failure_count,
                duration_seconds=progress.duration_seconds,
                processing_rate=progress.processing_rate,
            )

        except asyncio.TimeoutError:
            progress.current_status = BatchStatus.FAILED
            progress.end_time = datetime.utcnow()
            progress.error_message = (
                f"Processing timeout after {config.timeout} seconds"
            )

            logger.error(
                "Batch processing timed out", batch_id=batch_id, timeout=config.timeout
            )

        except Exception as e:
            progress.current_status = BatchStatus.FAILED
            progress.end_time = datetime.utcnow()
            progress.error_message = str(e)

            logger.error(
                "Batch processing failed",
                batch_id=batch_id,
                error=str(e),
                exc_info=True,
            )

            # Implement retry logic if configured
            if config.retry_attempts > 0:
                await self._schedule_retry(batch_id, batch_request, config)

        finally:
            # Store final progress
            if self.redis_client:
                try:
                    await self._store_batch_progress(batch_id, progress)
                except Exception as e:
                    logger.warning(f"Failed to store final batch progress: {e}")

    async def _schedule_retry(
        self, batch_id: str, batch_request: Dict[str, Any], config: BatchConfiguration
    ):
        """Schedule a retry for failed batch processing"""
        progress = self.active_batches.get(batch_id)
        if not progress:
            return

        # Update retry configuration
        config.retry_attempts -= 1

        if config.retry_attempts <= 0:
            logger.error(f"Maximum retry attempts exceeded for batch {batch_id}")
            return

        # Calculate retry delay with exponential backoff
        retry_delay = config.retry_delay
        if config.exponential_backoff:
            retry_delay *= 2 ** (3 - config.retry_attempts)  # Exponential backoff

        progress.current_status = BatchStatus.RETRYING

        logger.info(
            f"Scheduling retry for batch {batch_id}",
            retry_attempts_remaining=config.retry_attempts,
            retry_delay=retry_delay,
        )

        # Schedule retry after delay
        asyncio.create_task(self._delayed_retry(batch_request, config, retry_delay))

    async def _delayed_retry(
        self, batch_request: Dict[str, Any], config: BatchConfiguration, delay: float
    ):
        """Execute delayed retry of batch processing"""
        await asyncio.sleep(delay)

        # Re-queue the batch with updated config
        priority = config.priority
        queue = self.priority_queues[priority]
        await queue.put(batch_request)

    async def _periodic_cleanup(self):
        """Periodic cleanup of completed batches and expired data"""
        while not self.shutdown_event.is_set():
            try:
                await asyncio.sleep(300)  # Run every 5 minutes

                current_time = datetime.utcnow()
                expired_batches = []

                # Find expired batches (completed more than 1 hour ago)
                for batch_id, progress in self.active_batches.items():
                    if (
                        progress.current_status
                        in [
                            BatchStatus.COMPLETED,
                            BatchStatus.FAILED,
                            BatchStatus.CANCELLED,
                        ]
                        and progress.end_time
                        and (current_time - progress.end_time).total_seconds() > 3600
                    ):
                        expired_batches.append(batch_id)

                # Remove expired batches
                for batch_id in expired_batches:
                    del self.active_batches[batch_id]

                    # Clean up Redis data
                    if self.redis_client:
                        try:
                            await self._cleanup_batch_data(batch_id)
                        except Exception as e:
                            logger.warning(
                                f"Failed to cleanup Redis data for batch {batch_id}: {e}"
                            )

                if expired_batches:
                    logger.info(f"Cleaned up {len(expired_batches)} expired batches")

            except Exception as e:
                logger.error(f"Error in periodic cleanup: {e}", exc_info=True)

    async def _collect_metrics(self):
        """Collect and update processing metrics"""
        while not self.shutdown_event.is_set():
            try:
                await asyncio.sleep(60)  # Collect metrics every minute

                # Update memory usage metrics
                try:
                    import psutil

                    process = psutil.Process()
                    memory_mb = process.memory_info().rss / 1024 / 1024
                    self.statistics.peak_memory_usage_mb = max(
                        self.statistics.peak_memory_usage_mb, memory_mb
                    )
                except ImportError:
                    # psutil not available
                    pass

                # Store metrics in Redis
                if self.redis_client:
                    try:
                        metrics_key = "batch_processing:metrics"
                        metrics_data = {
                            "timestamp": datetime.utcnow().isoformat(),
                            "statistics": {
                                "total_batches_processed": self.statistics.total_batches_processed,
                                "total_transactions_processed": self.statistics.total_transactions_processed,
                                "success_rate": self.statistics.success_rate,
                                "failure_rate": self.statistics.failure_rate,
                                "average_processing_rate": self.statistics.average_processing_rate,
                                "peak_memory_usage_mb": self.statistics.peak_memory_usage_mb,
                                "uptime_seconds": self.statistics.uptime_seconds,
                            },
                            "active_batches": len(self.active_batches),
                            "queue_sizes": {
                                priority.value: queue.qsize()
                                for priority, queue in self.priority_queues.items()
                            },
                        }

                        self.redis_client.setex(
                            metrics_key,
                            3600,  # 1 hour TTL
                            json.dumps(metrics_data),
                        )

                    except Exception as e:
                        logger.warning(f"Failed to store metrics in Redis: {e}")

            except Exception as e:
                logger.error(f"Error in metrics collection: {e}", exc_info=True)

    async def _periodic_batch_processing(
        self, interval_minutes: int, priority: ProcessingPriority
    ):
        """Periodic batch processing background task"""
        logger.info(
            "Starting periodic batch processing",
            interval_minutes=interval_minutes,
            priority=priority.value,
        )

        while not self.shutdown_event.is_set():
            try:
                # Process all unprocessed transactions
                batch_id = await self.process_all_unprocessed_async(priority=priority)

                logger.info(
                    "Periodic batch processing started",
                    batch_id=batch_id,
                    interval_minutes=interval_minutes,
                )

                # Wait for the specified interval
                await asyncio.sleep(interval_minutes * 60)

            except Exception as e:
                logger.error(
                    "Error in periodic batch processing", error=str(e), exc_info=True
                )
                # Wait before retrying
                await asyncio.sleep(60)

    async def _store_batch_progress(self, batch_id: str, progress: BatchProgress):
        """Store batch progress in Redis"""
        if not self.redis_client:
            return

        progress_key = f"batch_processing:progress:{batch_id}"
        progress_data = {
            "batch_id": progress.batch_id,
            "total_transactions": progress.total_transactions,
            "processed_count": progress.processed_count,
            "success_count": progress.success_count,
            "failure_count": progress.failure_count,
            "current_status": progress.current_status.value,
            "start_time": progress.start_time.isoformat()
            if progress.start_time
            else None,
            "end_time": progress.end_time.isoformat() if progress.end_time else None,
            "error_message": progress.error_message,
            "processing_rate": progress.processing_rate,
            "progress_percentage": progress.progress_percentage,
            "duration_seconds": progress.duration_seconds,
            "estimated_completion": progress.estimated_completion.isoformat()
            if progress.estimated_completion
            else None,
        }

        self.redis_client.setex(
            progress_key,
            86400,  # 24 hours TTL
            json.dumps(progress_data),
        )

    async def _cleanup_batch_data(self, batch_id: str):
        """Clean up Redis data for a batch"""
        if not self.redis_client:
            return

        progress_key = f"batch_processing:progress:{batch_id}"
        self.redis_client.delete(progress_key)

    # Placeholder implementation methods for transaction processing
    # These would be implemented using the actual TransactionProcessor

    async def _count_unprocessed_transactions(
        self, client_id: Optional[str] = None
    ) -> int:
        """Count unprocessed transactions"""
        # This would use the TransactionReader to count unprocessed transactions
        # Placeholder implementation
        try:
            async with get_async_external_session() as session:
                # Placeholder query - would use actual ExternalTransaction model
                from sqlalchemy import text

                if client_id:
                    query = text("""
                        SELECT COUNT(*) 
                        FROM dbo.rulepolicyexecutions 
                        WHERE processed = false AND client_id = :client_id
                    """)
                    result = await session.execute(query, {"client_id": client_id})
                else:
                    query = text("""
                        SELECT COUNT(*) 
                        FROM dbo.rulepolicyexecutions 
                        WHERE processed = false
                    """)
                    result = await session.execute(query)

                count = result.scalar()
                return count or 0

        except Exception as e:
            logger.error(
                f"Failed to count unprocessed transactions: {e}", exc_info=True
            )
            return 0

    async def _count_transactions_in_date_range(
        self, start_date: datetime, end_date: datetime, client_id: Optional[str] = None
    ) -> int:
        """Count transactions in date range"""
        # Placeholder implementation
        try:
            async with get_async_external_session() as session:
                from sqlalchemy import text

                if client_id:
                    query = text("""
                        SELECT COUNT(*) 
                        FROM dbo.rulepolicyexecutions 
                        WHERE transaction_date >= :start_date 
                        AND transaction_date <= :end_date 
                        AND client_id = :client_id
                    """)
                    result = await session.execute(
                        query,
                        {
                            "start_date": start_date,
                            "end_date": end_date,
                            "client_id": client_id,
                        },
                    )
                else:
                    query = text("""
                        SELECT COUNT(*) 
                        FROM dbo.rulepolicyexecutions 
                        WHERE transaction_date >= :start_date 
                        AND transaction_date <= :end_date
                    """)
                    result = await session.execute(
                        query, {"start_date": start_date, "end_date": end_date}
                    )

                count = result.scalar()
                return count or 0

        except Exception as e:
            logger.error(
                f"Failed to count transactions in date range: {e}", exc_info=True
            )
            return 0

    async def _count_failed_transactions(self, max_attempts: int) -> int:
        """Count failed transactions eligible for retry"""
        # Placeholder implementation
        try:
            async with get_async_local_session() as session:
                from sqlalchemy import text

                query = text("""
                    SELECT COUNT(*) 
                    FROM processing_logs 
                    WHERE status = 'failed' 
                    AND attempt_count < :max_attempts
                """)
                result = await session.execute(query, {"max_attempts": max_attempts})

                count = result.scalar()
                return count or 0

        except Exception as e:
            logger.error(f"Failed to count failed transactions: {e}", exc_info=True)
            return 0

    async def _process_all_unprocessed_impl(self):
        """Implementation for processing all unprocessed transactions"""
        # This would use the actual TransactionProcessor
        # Placeholder implementation that simulates processing
        batch_id = None
        for batch_id, progress in self.active_batches.items():
            if progress.current_status == BatchStatus.RUNNING:
                break

        if not batch_id:
            return

        progress = self.active_batches[batch_id]

        # Simulate processing with progress updates
        for _i in range(progress.total_transactions):
            if self.shutdown_event.is_set():
                break

            # Simulate processing time
            await asyncio.sleep(0.1)

            # Update progress
            progress.processed_count += 1
            progress.success_count += 1  # Assume success for simulation
            progress.update_rate()

            # Log progress every 10 transactions
            if progress.processed_count % 10 == 0:
                logger.info(
                    "Processing progress",
                    batch_id=batch_id,
                    processed=progress.processed_count,
                    total=progress.total_transactions,
                    percentage=progress.progress_percentage,
                )

    async def _process_client_transactions_impl(self, client_id: str):
        """Implementation for processing client transactions"""
        # Placeholder implementation similar to _process_all_unprocessed_impl
        await self._process_all_unprocessed_impl()

    async def _process_date_range_impl(
        self, start_date: datetime, end_date: datetime, client_id: Optional[str]
    ):
        """Implementation for processing transactions in date range"""
        # Placeholder implementation similar to _process_all_unprocessed_impl
        await self._process_all_unprocessed_impl()

    async def _reprocess_failed_transactions_impl(self, max_attempts: int):
        """Implementation for reprocessing failed transactions"""
        # Placeholder implementation similar to _process_all_unprocessed_impl
        await self._process_all_unprocessed_impl()
