"""
Automated processing scheduler service
"""

import asyncio
import logging
from datetime import datetime, timedelta
from typing import Dict

from app.services.transactions.processor import TransactionProcessor

logger = logging.getLogger(__name__)


class SchedulerService:
    """Service for scheduling automated processing tasks"""

    def __init__(self):
        self.transaction_processor = TransactionProcessor()
        self.is_running = False
        self.tasks: Dict[str, asyncio.Task] = {}

        # Default intervals (in minutes)
        self.intervals = {
            "transaction_processing": 30,  # Process transactions every 30 minutes
            "health_check": 5,  # Health check every 5 minutes
            "cleanup": 60 * 6,  # Cleanup every 6 hours
        }

    async def start_scheduler(self):
        """Start all scheduled tasks"""
        if self.is_running:
            logger.warning("Scheduler is already running")
            return

        self.is_running = True
        logger.info("Starting automated scheduler...")

        # Start individual scheduled tasks
        self.tasks["transaction_processing"] = asyncio.create_task(
            self._scheduled_transaction_processing()
        )

        self.tasks["health_check"] = asyncio.create_task(self._scheduled_health_check())

        self.tasks["cleanup"] = asyncio.create_task(self._scheduled_cleanup())

        logger.info("All scheduled tasks started")

    async def stop_scheduler(self):
        """Stop all scheduled tasks"""
        if not self.is_running:
            return

        self.is_running = False
        logger.info("Stopping automated scheduler...")

        # Cancel all tasks
        for name, task in self.tasks.items():
            if not task.done():
                task.cancel()
                try:
                    await task
                except asyncio.CancelledError:
                    logger.info(f"Task {name} cancelled")

        self.tasks.clear()
        logger.info("Scheduler stopped")

    async def _scheduled_transaction_processing(self):
        """Scheduled transaction processing task"""
        interval = self.intervals["transaction_processing"]
        logger.info(
            f"Starting scheduled transaction processing (every {interval} minutes)"
        )

        while self.is_running:
            try:
                await asyncio.sleep(interval * 60)  # Convert to seconds

                if not self.is_running:
                    break

                logger.info("Running scheduled transaction processing...")

                # Process transactions in background
                metrics = (
                    await self.transaction_processor.process_transactions_batch_async()
                )

                logger.info(
                    f"Scheduled processing completed - "
                    f"Processed: {metrics.processed_count}, "
                    f"Success: {metrics.success_count}, "
                    f"Errors: {metrics.failure_count}"
                )

            except asyncio.CancelledError:
                logger.info("Scheduled transaction processing cancelled")
                break
            except Exception as e:
                logger.error(f"Error in scheduled transaction processing: {e}")
                # Continue running even if one iteration fails
                continue

    async def _scheduled_health_check(self):
        """Scheduled health check task"""
        interval = self.intervals["health_check"]
        logger.info(f"Starting scheduled health checks (every {interval} minutes)")

        while self.is_running:
            try:
                await asyncio.sleep(interval * 60)

                if not self.is_running:
                    break

                logger.debug("Running scheduled health check...")

                # Basic health check - verify services are responsive
                health_status = await self._check_system_health()

                if not health_status["healthy"]:
                    logger.warning(f"Health check failed: {health_status['message']}")
                else:
                    logger.debug("Health check passed")

            except asyncio.CancelledError:
                logger.info("Scheduled health check cancelled")
                break
            except Exception as e:
                logger.error(f"Error in scheduled health check: {e}")
                continue

    async def _scheduled_cleanup(self):
        """Scheduled cleanup task"""
        interval = self.intervals["cleanup"]
        logger.info(f"Starting scheduled cleanup (every {interval} minutes)")

        while self.is_running:
            try:
                await asyncio.sleep(interval * 60)

                if not self.is_running:
                    break

                logger.info("Running scheduled cleanup...")

                # Cleanup old processing metrics
                await self._cleanup_old_metrics()

                logger.info("Scheduled cleanup completed")

            except asyncio.CancelledError:
                logger.info("Scheduled cleanup cancelled")
                break
            except Exception as e:
                logger.error(f"Error in scheduled cleanup: {e}")
                continue

    async def _check_system_health(self) -> Dict[str, any]:
        """Basic system health check"""
        try:
            # Check if transaction processor is responsive
            if len(self.transaction_processor._active_batches) > 10:
                return {"healthy": False, "message": "Too many active batches"}

            # Add more health checks here
            return {"healthy": True, "message": "System healthy"}

        except Exception as e:
            return {"healthy": False, "message": f"Health check failed: {str(e)}"}

    async def _cleanup_old_metrics(self):
        """Clean up old processing metrics"""
        try:
            # Remove metrics older than 24 hours
            cutoff_time = datetime.utcnow() - timedelta(hours=24)

            metrics_to_remove = []
            for (
                batch_id,
                metrics,
            ) in self.transaction_processor._processing_stats.items():
                if metrics.start_time < cutoff_time:
                    metrics_to_remove.append(batch_id)

            for batch_id in metrics_to_remove:
                del self.transaction_processor._processing_stats[batch_id]
                logger.debug(f"Cleaned up old metrics for batch {batch_id}")

            if metrics_to_remove:
                logger.info(f"Cleaned up {len(metrics_to_remove)} old metric records")

        except Exception as e:
            logger.error(f"Error during metrics cleanup: {e}")

    def get_scheduler_status(self) -> Dict[str, any]:
        """Get current scheduler status"""
        return {
            "is_running": self.is_running,
            "active_tasks": list(self.tasks.keys()),
            "task_status": {
                name: not task.done() if task else False
                for name, task in self.tasks.items()
            },
            "intervals": self.intervals,
        }

    def update_interval(self, task_name: str, interval_minutes: int):
        """Update interval for a specific task (requires restart)"""
        if task_name in self.intervals:
            self.intervals[task_name] = interval_minutes
            logger.info(
                f"Updated interval for {task_name} to {interval_minutes} minutes"
            )
        else:
            logger.warning(f"Unknown task: {task_name}")

    async def trigger_manual_processing(self) -> Dict[str, any]:
        """Manually trigger transaction processing"""
        try:
            logger.info("Manual transaction processing triggered")
            metrics = (
                await self.transaction_processor.process_transactions_batch_async()
            )

            return {
                "success": True,
                "message": "Manual processing completed",
                "metrics": {
                    "processed_count": metrics.processed_count,
                    "success_count": metrics.success_count,
                    "failure_count": metrics.failure_count,
                    "batch_id": metrics.batch_id,
                },
            }
        except Exception as e:
            logger.error(f"Manual processing failed: {e}")
            return {"success": False, "message": f"Manual processing failed: {str(e)}"}


# Global scheduler instance
scheduler_service = SchedulerService()
