"""
Async transaction reader service for reading from external dbo.rulepolicyexecutions table.

This module provides the TransactionReader class that handles async reading operations
from the external database while maintaining read-only access and providing efficient
batch processing capabilities for transaction data.
"""

import logging
import time
from contextlib import asynccontextmanager
from datetime import date, datetime
from decimal import Decimal
from typing import Any, AsyncGenerator, Dict, List, Optional

from sqlalchemy import and_, func
from sqlalchemy.exc import DisconnectionError, OperationalError
from sqlalchemy.ext.asyncio import AsyncSession

from app.config.settings import settings
from app.database.connection import (
    ExternalDatabaseError,
    get_async_external_session,
    retry_on_database_error,
)
from app.models.external_transactions import (
    ExternalTransaction,
)

# Configure logging
logger = logging.getLogger(__name__)


class TransactionReaderError(Exception):
    """Custom exception for transaction reader errors"""

    pass


class TransactionReader:
    """
    Async transaction reader service for reading from external database.

    This class provides async methods for reading transactions from the external
    dbo.rulepolicyexecutions table with support for filtering, pagination, and
    efficient batch processing.
    """

    def __init__(self):
        """Initialize the transaction reader."""
        self.batch_size = settings.app.batch_size
        self.max_workers = settings.app.max_workers
        self.processing_timeout = settings.app.processing_timeout

        # Performance metrics
        self._read_count = 0
        self._error_count = 0
        self._total_read_time = 0.0

        logger.info("TransactionReader initialized")

    @asynccontextmanager
    async def _get_session(self) -> AsyncGenerator[AsyncSession, None]:
        """Get async external database session with proper error handling."""
        try:
            async with get_async_external_session() as session:
                yield session
        except (OperationalError, DisconnectionError) as e:
            logger.error(f"External database connection error: {e}")
            raise ExternalDatabaseError(
                f"Failed to connect to external database: {e}"
            ) from e
        except Exception as e:
            logger.error(f"Unexpected error getting external database session: {e}")
            raise TransactionReaderError(f"Database session error: {e}") from e

    def _record_read_metrics(
        self, operation: str, duration: float, count: int = 1, error: bool = False
    ):
        """Record performance metrics for read operations."""
        self._read_count += count
        self._total_read_time += duration

        if error:
            self._error_count += 1

        logger.debug(
            f"Read metrics - Operation: {operation}, Duration: {duration:.3f}s, "
            f"Count: {count}, Error: {error}"
        )

    @retry_on_database_error(max_retries=3, delay=1.0)
    async def get_unprocessed_transactions_async(
        self, client_id: Optional[str] = None, limit: Optional[int] = None
    ) -> List[ExternalTransaction]:
        """
        Get transactions ready for processing (completed but not processed).

        Args:
            client_id: Optional client ID to filter by
            limit: Optional limit on number of transactions to return

        Returns:
            List of unprocessed ExternalTransaction objects

        Raises:
            TransactionReaderError: If reading fails
            ExternalDatabaseError: If database connection fails
        """
        start_time = time.time()

        try:
            async with self._get_session() as session:
                query = session.query(ExternalTransaction).filter(
                    and_(
                        ExternalTransaction.status == "completed",
                        not ExternalTransaction.processed,
                    )
                )

                if client_id:
                    query = query.filter(ExternalTransaction.client_id == client_id)

                # Order by transaction date for consistent processing
                query = query.order_by(ExternalTransaction.transaction_date.asc())

                if limit:
                    query = query.limit(limit)

                result = await query.all()

                duration = time.time() - start_time
                self._record_read_metrics(
                    "get_unprocessed_transactions", duration, len(result)
                )

                logger.info(
                    f"Retrieved {len(result)} unprocessed transactions"
                    f"{f' for client {client_id}' if client_id else ''}"
                    f" in {duration:.3f}s"
                )

                return result

        except Exception as e:
            duration = time.time() - start_time
            self._record_read_metrics(
                "get_unprocessed_transactions", duration, error=True
            )
            logger.error(f"Error getting unprocessed transactions: {e}")
            raise TransactionReaderError(
                f"Failed to get unprocessed transactions: {e}"
            ) from e

    @retry_on_database_error(max_retries=3, delay=1.0)
    async def get_transactions_by_date_range_async(
        self, start_date: date, end_date: date, client_id: Optional[str] = None
    ) -> List[ExternalTransaction]:
        """
        Get transactions within a specific date range.

        Args:
            start_date: Start date for the range (inclusive)
            end_date: End date for the range (inclusive)
            client_id: Optional client ID to filter by

        Returns:
            List of ExternalTransaction objects within the date range

        Raises:
            TransactionReaderError: If reading fails
            ExternalDatabaseError: If database connection fails
        """
        start_time = time.time()

        try:
            async with self._get_session() as session:
                query = session.query(ExternalTransaction).filter(
                    and_(
                        ExternalTransaction.transaction_date >= start_date,
                        ExternalTransaction.transaction_date <= end_date,
                    )
                )

                if client_id:
                    query = query.filter(ExternalTransaction.client_id == client_id)

                # Order by transaction date descending for recent first
                query = query.order_by(ExternalTransaction.transaction_date.desc())

                result = await query.all()

                duration = time.time() - start_time
                self._record_read_metrics(
                    "get_transactions_by_date_range", duration, len(result)
                )

                logger.info(
                    f"Retrieved {len(result)} transactions between {start_date} and {end_date}"
                    f"{f' for client {client_id}' if client_id else ''}"
                    f" in {duration:.3f}s"
                )

                return result

        except Exception as e:
            duration = time.time() - start_time
            self._record_read_metrics(
                "get_transactions_by_date_range", duration, error=True
            )
            logger.error(f"Error getting transactions by date range: {e}")
            raise TransactionReaderError(
                f"Failed to get transactions by date range: {e}"
            ) from e

    @retry_on_database_error(max_retries=3, delay=1.0)
    async def get_billable_transactions_batch_async(
        self, batch_size: int, offset: int = 0
    ) -> List[ExternalTransaction]:
        """
        Get billable transactions in batches for paginated processing.

        Args:
            batch_size: Number of transactions to return
            offset: Number of transactions to skip

        Returns:
            List of billable ExternalTransaction objects

        Raises:
            TransactionReaderError: If reading fails
            ExternalDatabaseError: If database connection fails
        """
        start_time = time.time()

        try:
            async with self._get_session() as session:
                query = (
                    session.query(ExternalTransaction)
                    .filter(
                        and_(
                            ExternalTransaction.status == "completed",
                            not ExternalTransaction.processed,
                        )
                    )
                    .order_by(
                        ExternalTransaction.transaction_date.asc(),
                        ExternalTransaction.created_at.asc(),
                    )
                    .offset(offset)
                    .limit(batch_size)
                )

                result = await query.all()

                duration = time.time() - start_time
                self._record_read_metrics(
                    "get_billable_transactions_batch", duration, len(result)
                )

                logger.debug(
                    f"Retrieved batch of {len(result)} billable transactions "
                    f"(offset: {offset}, batch_size: {batch_size}) in {duration:.3f}s"
                )

                return result

        except Exception as e:
            duration = time.time() - start_time
            self._record_read_metrics(
                "get_billable_transactions_batch", duration, error=True
            )
            logger.error(f"Error getting billable transactions batch: {e}")
            raise TransactionReaderError(
                f"Failed to get billable transactions batch: {e}"
            ) from e

    @retry_on_database_error(max_retries=3, delay=1.0)
    async def count_unprocessed_transactions_async(
        self, client_id: Optional[str] = None
    ) -> int:
        """
        Count unprocessed transactions for batch planning.

        Args:
            client_id: Optional client ID to filter by

        Returns:
            Number of unprocessed transactions

        Raises:
            TransactionReaderError: If counting fails
            ExternalDatabaseError: If database connection fails
        """
        start_time = time.time()

        try:
            async with self._get_session() as session:
                query = session.query(func.count(ExternalTransaction.id)).filter(
                    and_(
                        ExternalTransaction.status == "completed",
                        not ExternalTransaction.processed,
                    )
                )

                if client_id:
                    query = query.filter(ExternalTransaction.client_id == client_id)

                result = await query.scalar()
                count = result or 0

                duration = time.time() - start_time
                self._record_read_metrics("count_unprocessed_transactions", duration, 1)

                logger.info(
                    f"Counted {count} unprocessed transactions"
                    f"{f' for client {client_id}' if client_id else ''}"
                    f" in {duration:.3f}s"
                )

                return count

        except Exception as e:
            duration = time.time() - start_time
            self._record_read_metrics(
                "count_unprocessed_transactions", duration, error=True
            )
            logger.error(f"Error counting unprocessed transactions: {e}")
            raise TransactionReaderError(
                f"Failed to count unprocessed transactions: {e}"
            ) from e

    async def stream_unprocessed_transactions(
        self, client_id: Optional[str] = None, batch_size: Optional[int] = None
    ) -> AsyncGenerator[List[ExternalTransaction], None]:
        """
        Async generator that yields transactions in configurable batch sizes.

        This method provides memory-efficient streaming of transactions by yielding
        batches rather than loading all transactions at once.

        Args:
            client_id: Optional client ID to filter by
            batch_size: Optional batch size (defaults to settings.app.batch_size)

        Yields:
            Lists of ExternalTransaction objects in batches

        Raises:
            TransactionReaderError: If streaming fails
            ExternalDatabaseError: If database connection fails
        """
        effective_batch_size = batch_size or self.batch_size
        offset = 0
        total_yielded = 0

        logger.info(
            f"Starting transaction stream with batch size {effective_batch_size}"
            f"{f' for client {client_id}' if client_id else ''}"
        )

        try:
            while True:
                start_time = time.time()

                async with self._get_session() as session:
                    query = session.query(ExternalTransaction).filter(
                        and_(
                            ExternalTransaction.status == "completed",
                            not ExternalTransaction.processed,
                        )
                    )

                    if client_id:
                        query = query.filter(ExternalTransaction.client_id == client_id)

                    # Consistent ordering for reliable pagination
                    query = (
                        query.order_by(
                            ExternalTransaction.transaction_date.asc(),
                            ExternalTransaction.created_at.asc(),
                        )
                        .offset(offset)
                        .limit(effective_batch_size)
                    )

                    batch = await query.all()

                    duration = time.time() - start_time
                    self._record_read_metrics(
                        "stream_unprocessed_transactions", duration, len(batch)
                    )

                    if not batch:
                        logger.info(
                            f"Transaction stream completed. Total yielded: {total_yielded}"
                        )
                        break

                    total_yielded += len(batch)
                    offset += len(batch)

                    logger.debug(
                        f"Yielding batch of {len(batch)} transactions "
                        f"(offset: {offset - len(batch)}, total: {total_yielded}) "
                        f"in {duration:.3f}s"
                    )

                    yield batch

                    # If we got fewer transactions than requested, we've reached the end
                    if len(batch) < effective_batch_size:
                        logger.info(
                            f"Transaction stream completed. Total yielded: {total_yielded}"
                        )
                        break

        except Exception as e:
            logger.error(f"Error in transaction stream: {e}")
            raise TransactionReaderError(f"Failed to stream transactions: {e}") from e

    @retry_on_database_error(max_retries=3, delay=1.0)
    async def get_transactions_by_status_async(
        self, status: str, client_id: Optional[str] = None, limit: Optional[int] = None
    ) -> List[ExternalTransaction]:
        """
        Get transactions by status.

        Args:
            status: Transaction status to filter by
            client_id: Optional client ID to filter by
            limit: Optional limit on number of transactions to return

        Returns:
            List of ExternalTransaction objects with the specified status

        Raises:
            TransactionReaderError: If reading fails
            ExternalDatabaseError: If database connection fails
        """
        start_time = time.time()

        try:
            async with self._get_session() as session:
                query = session.query(ExternalTransaction).filter(
                    ExternalTransaction.status == status.lower()
                )

                if client_id:
                    query = query.filter(ExternalTransaction.client_id == client_id)

                query = query.order_by(ExternalTransaction.transaction_date.desc())

                if limit:
                    query = query.limit(limit)

                result = await query.all()

                duration = time.time() - start_time
                self._record_read_metrics(
                    "get_transactions_by_status", duration, len(result)
                )

                logger.info(
                    f"Retrieved {len(result)} transactions with status '{status}'"
                    f"{f' for client {client_id}' if client_id else ''}"
                    f" in {duration:.3f}s"
                )

                return result

        except Exception as e:
            duration = time.time() - start_time
            self._record_read_metrics(
                "get_transactions_by_status", duration, error=True
            )
            logger.error(f"Error getting transactions by status: {e}")
            raise TransactionReaderError(
                f"Failed to get transactions by status: {e}"
            ) from e

    @retry_on_database_error(max_retries=3, delay=1.0)
    async def get_client_transaction_summary_async(
        self,
        client_id: str,
        start_date: Optional[date] = None,
        end_date: Optional[date] = None,
    ) -> Dict[str, Any]:
        """
        Get transaction summary for a client.

        Args:
            client_id: Client ID to get summary for
            start_date: Optional start date for filtering
            end_date: Optional end date for filtering

        Returns:
            Dictionary containing transaction summary statistics

        Raises:
            TransactionReaderError: If reading fails
            ExternalDatabaseError: If database connection fails
        """
        start_time = time.time()

        try:
            async with self._get_session() as session:
                query = session.query(
                    func.count(ExternalTransaction.id).label("transaction_count"),
                    func.sum(ExternalTransaction.amount).label("total_amount"),
                    func.avg(ExternalTransaction.amount).label("average_amount"),
                    func.min(ExternalTransaction.amount).label("min_amount"),
                    func.max(ExternalTransaction.amount).label("max_amount"),
                    func.count(func.case([(ExternalTransaction.processed, 1)])).label(
                        "processed_count"
                    ),
                    func.count(
                        func.case([(ExternalTransaction.processed == False, 1)])
                    ).label("unprocessed_count"),
                ).filter(ExternalTransaction.client_id == client_id)

                if start_date:
                    query = query.filter(
                        ExternalTransaction.transaction_date >= start_date
                    )
                if end_date:
                    query = query.filter(
                        ExternalTransaction.transaction_date <= end_date
                    )

                result = await query.first()

                summary = {
                    "client_id": client_id,
                    "transaction_count": result.transaction_count or 0,
                    "total_amount": float(result.total_amount or 0),
                    "average_amount": float(result.average_amount or 0),
                    "min_amount": float(result.min_amount or 0),
                    "max_amount": float(result.max_amount or 0),
                    "processed_count": result.processed_count or 0,
                    "unprocessed_count": result.unprocessed_count or 0,
                    "date_range": {
                        "start": start_date.isoformat() if start_date else None,
                        "end": end_date.isoformat() if end_date else None,
                    },
                }

                duration = time.time() - start_time
                self._record_read_metrics("get_client_transaction_summary", duration, 1)

                logger.info(
                    f"Generated transaction summary for client {client_id} "
                    f"({summary['transaction_count']} transactions) in {duration:.3f}s"
                )

                return summary

        except Exception as e:
            duration = time.time() - start_time
            self._record_read_metrics(
                "get_client_transaction_summary", duration, error=True
            )
            logger.error(f"Error getting client transaction summary: {e}")
            raise TransactionReaderError(
                f"Failed to get client transaction summary: {e}"
            ) from e

    @retry_on_database_error(max_retries=3, delay=1.0)
    async def get_transactions_by_amount_range_async(
        self,
        min_amount: Decimal,
        max_amount: Decimal,
        client_id: Optional[str] = None,
        limit: Optional[int] = None,
    ) -> List[ExternalTransaction]:
        """
        Get transactions within an amount range.

        Args:
            min_amount: Minimum transaction amount (inclusive)
            max_amount: Maximum transaction amount (inclusive)
            client_id: Optional client ID to filter by
            limit: Optional limit on number of transactions to return

        Returns:
            List of ExternalTransaction objects within the amount range

        Raises:
            TransactionReaderError: If reading fails
            ExternalDatabaseError: If database connection fails
        """
        start_time = time.time()

        try:
            async with self._get_session() as session:
                query = session.query(ExternalTransaction).filter(
                    and_(
                        ExternalTransaction.amount >= min_amount,
                        ExternalTransaction.amount <= max_amount,
                    )
                )

                if client_id:
                    query = query.filter(ExternalTransaction.client_id == client_id)

                query = query.order_by(ExternalTransaction.amount.desc())

                if limit:
                    query = query.limit(limit)

                result = await query.all()

                duration = time.time() - start_time
                self._record_read_metrics(
                    "get_transactions_by_amount_range", duration, len(result)
                )

                logger.info(
                    f"Retrieved {len(result)} transactions between {min_amount} and {max_amount}"
                    f"{f' for client {client_id}' if client_id else ''}"
                    f" in {duration:.3f}s"
                )

                return result

        except Exception as e:
            duration = time.time() - start_time
            self._record_read_metrics(
                "get_transactions_by_amount_range", duration, error=True
            )
            logger.error(f"Error getting transactions by amount range: {e}")
            raise TransactionReaderError(
                f"Failed to get transactions by amount range: {e}"
            ) from e

    async def health_check_async(self) -> Dict[str, Any]:
        """
        Perform health check on the transaction reader.

        Returns:
            Dictionary containing health check results
        """
        start_time = time.time()
        health_status = {
            "service": "TransactionReader",
            "status": "healthy",
            "timestamp": datetime.utcnow().isoformat(),
            "metrics": {
                "total_reads": self._read_count,
                "total_errors": self._error_count,
                "total_read_time": self._total_read_time,
                "average_read_time": (
                    self._total_read_time / self._read_count
                    if self._read_count > 0
                    else 0
                ),
                "error_rate": (
                    self._error_count / self._read_count if self._read_count > 0 else 0
                ),
            },
        }

        try:
            # Test basic connectivity and query
            async with self._get_session() as session:
                test_query = session.query(func.count(ExternalTransaction.id))
                result = await test_query.scalar()

                health_status["database"] = {
                    "connection": "ok",
                    "total_transactions": result or 0,
                }

                # Test unprocessed count
                unprocessed_count = await self.count_unprocessed_transactions_async()
                health_status["database"]["unprocessed_transactions"] = (
                    unprocessed_count
                )

        except Exception as e:
            health_status["status"] = "unhealthy"
            health_status["database"] = {"connection": "failed", "error": str(e)}
            logger.error(f"Health check failed: {e}")

        duration = time.time() - start_time
        health_status["health_check_duration"] = duration

        return health_status

    def get_performance_metrics(self) -> Dict[str, Any]:
        """
        Get performance metrics for the transaction reader.

        Returns:
            Dictionary containing performance metrics
        """
        return {
            "total_reads": self._read_count,
            "total_errors": self._error_count,
            "total_read_time": self._total_read_time,
            "average_read_time": (
                self._total_read_time / self._read_count if self._read_count > 0 else 0
            ),
            "error_rate": (
                self._error_count / self._read_count if self._read_count > 0 else 0
            ),
            "batch_size": self.batch_size,
            "max_workers": self.max_workers,
            "processing_timeout": self.processing_timeout,
        }

    def reset_metrics(self):
        """Reset performance metrics."""
        self._read_count = 0
        self._error_count = 0
        self._total_read_time = 0.0
        logger.info("Performance metrics reset")


# Utility functions for common transaction reading operations
async def get_billable_transactions_for_client(
    client_id: str, start_date: Optional[date] = None, end_date: Optional[date] = None
) -> List[ExternalTransaction]:
    """
    Utility function to get billable transactions for a specific client.

    Args:
        client_id: Client ID to get transactions for
        start_date: Optional start date for filtering
        end_date: Optional end date for filtering

    Returns:
        List of billable ExternalTransaction objects
    """
    reader = TransactionReader()

    if start_date and end_date:
        transactions = await reader.get_transactions_by_date_range_async(
            start_date, end_date, client_id
        )
        # Filter for billable transactions
        return [t for t in transactions if t.is_billable()]
    else:
        return await reader.get_unprocessed_transactions_async(client_id)


async def stream_all_unprocessed_transactions(
    batch_size: Optional[int] = None,
) -> AsyncGenerator[List[ExternalTransaction], None]:
    """
    Utility function to stream all unprocessed transactions across all clients.

    Args:
        batch_size: Optional batch size for streaming

    Yields:
        Lists of ExternalTransaction objects in batches
    """
    reader = TransactionReader()
    async for batch in reader.stream_unprocessed_transactions(batch_size=batch_size):
        yield batch


# Export main classes and functions
__all__ = [
    "TransactionReader",
    "TransactionReaderError",
    "get_billable_transactions_for_client",
    "stream_all_unprocessed_transactions",
]
