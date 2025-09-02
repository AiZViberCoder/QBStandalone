"""
Transaction processing orchestrator that coordinates reading, validation, calculation, and persistence.

This module implements the main transaction processing pipeline that orchestrates the complete
workflow from reading unprocessed transactions to creating invoice previews. It provides
async batch processing with configurable concurrency and comprehensive error handling.
"""

import asyncio
import logging
import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Any, Dict, List, Optional, Set

from sqlalchemy import and_, text
from sqlalchemy.orm import selectinload

from app.config.settings import settings
from app.database.connection import (
    DatabaseConnectionError,
    ExternalDatabaseError,
    get_async_external_session,
    get_async_local_session,
)
from app.models.client_policies import ClientPolicy
from app.models.external_transactions import ExternalTransaction, ProcessingLog
from app.models.interpreted_rules import InterpretedRule
from app.models.invoice_previews import InvoicePreview, InvoiceStatus

# Configure logging
logger = logging.getLogger(__name__)


@dataclass
class ProcessingMetrics:
    """Metrics for transaction processing operations"""

    batch_id: str
    start_time: datetime
    end_time: Optional[datetime] = None
    total_transactions: int = 0
    processed_count: int = 0
    success_count: int = 0
    failure_count: int = 0
    skipped_count: int = 0
    errors: List[Dict[str, Any]] = field(default_factory=list)

    @property
    def duration(self) -> Optional[float]:
        """Get processing duration in seconds"""
        if self.end_time and self.start_time:
            return (self.end_time - self.start_time).total_seconds()
        return None

    @property
    def success_rate(self) -> float:
        """Get success rate as percentage"""
        if self.processed_count == 0:
            return 0.0
        return (self.success_count / self.processed_count) * 100

    @property
    def throughput(self) -> Optional[float]:
        """Get transactions per second"""
        if self.duration and self.duration > 0:
            return self.processed_count / self.duration
        return None

    def to_dict(self) -> Dict[str, Any]:
        """Convert metrics to dictionary"""
        return {
            "batch_id": self.batch_id,
            "start_time": self.start_time.isoformat(),
            "end_time": self.end_time.isoformat() if self.end_time else None,
            "duration": self.duration,
            "total_transactions": self.total_transactions,
            "processed_count": self.processed_count,
            "success_count": self.success_count,
            "failure_count": self.failure_count,
            "skipped_count": self.skipped_count,
            "success_rate": self.success_rate,
            "throughput": self.throughput,
            "errors": self.errors,
        }


@dataclass
class ProcessingResult:
    """Result of processing a single transaction"""

    transaction_id: str
    client_id: str
    success: bool
    invoice_preview_id: Optional[str] = None
    error_message: Optional[str] = None
    error_type: Optional[str] = None
    processing_duration: Optional[float] = None
    skipped: bool = False
    skip_reason: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        """Convert result to dictionary"""
        return {
            "transaction_id": self.transaction_id,
            "client_id": self.client_id,
            "success": self.success,
            "invoice_preview_id": self.invoice_preview_id,
            "error_message": self.error_message,
            "error_type": self.error_type,
            "processing_duration": self.processing_duration,
            "skipped": self.skipped,
            "skip_reason": self.skip_reason,
        }


@dataclass
class ClientProcessingContext:
    """Context for processing transactions for a specific client"""

    client_id: str
    policy: Optional[ClientPolicy]
    interpreted_rule: Optional[InterpretedRule]
    transactions: List[ExternalTransaction]

    @property
    def has_valid_policy(self) -> bool:
        """Check if client has valid policy and rules"""
        return (
            self.policy is not None
            and self.policy.active
            and self.interpreted_rule is not None
            and self.interpreted_rule.is_validated()
        )

    @property
    def skip_reason(self) -> Optional[str]:
        """Get reason for skipping if policy is invalid"""
        if not self.policy:
            return "No policy found for client"
        if not self.policy.active:
            return "Client policy is not active"
        if not self.interpreted_rule:
            return "No interpreted rule found for client"
        if not self.interpreted_rule.is_validated():
            return "Interpreted rule is not validated"
        return None


class TransactionProcessor:
    """
    Main transaction processing orchestrator that coordinates the complete pipeline.

    This class orchestrates reading unprocessed transactions, validating them,
    applying billing rules, and creating invoice previews. It provides async
    batch processing with configurable concurrency and comprehensive error handling.
    """

    def __init__(self):
        self.batch_size = settings.app.batch_size
        self.max_workers = settings.app.max_workers
        self.processing_timeout = settings.app.processing_timeout
        self.retry_attempts = 3
        self.retry_delay = 1.0

        # Processing state
        self._active_batches: Set[str] = set()
        self._processing_stats: Dict[str, ProcessingMetrics] = {}

        logger.info(
            f"TransactionProcessor initialized with batch_size={self.batch_size}, "
            f"max_workers={self.max_workers}, timeout={self.processing_timeout}"
        )

    async def process_transactions_batch_async(
        self, client_id: Optional[str] = None, batch_size: Optional[int] = None
    ) -> ProcessingMetrics:
        """
        Main processing method that orchestrates the complete transaction processing pipeline.

        Args:
            client_id: Optional client ID to process transactions for specific client
            batch_size: Optional batch size override

        Returns:
            ProcessingMetrics: Comprehensive metrics about the processing operation
        """
        batch_id = str(uuid.uuid4())
        effective_batch_size = batch_size or self.batch_size

        metrics = ProcessingMetrics(batch_id=batch_id, start_time=datetime.utcnow())

        self._active_batches.add(batch_id)
        self._processing_stats[batch_id] = metrics

        try:
            logger.info(
                f"Starting batch processing {batch_id} for client_id={client_id}, "
                f"batch_size={effective_batch_size}"
            )

            # Read unprocessed transactions
            transactions = await self._read_unprocessed_transactions(
                client_id=client_id, limit=effective_batch_size
            )

            metrics.total_transactions = len(transactions)

            if not transactions:
                logger.info(f"No unprocessed transactions found for batch {batch_id}")
                return metrics

            logger.info(
                f"Found {len(transactions)} unprocessed transactions for batch {batch_id}"
            )

            # Group transactions by client for efficient processing
            client_groups = await self._group_transactions_by_client(transactions)

            # Load client policies and rules for all clients
            client_contexts = await self._load_client_contexts(client_groups)

            # Process transactions by client with concurrency control
            semaphore = asyncio.Semaphore(self.max_workers)
            processing_tasks = []

            for client_context in client_contexts.values():
                task = self._process_client_transactions_with_semaphore(
                    semaphore, client_context, metrics
                )
                processing_tasks.append(task)

            # Wait for all client processing to complete
            await asyncio.gather(*processing_tasks, return_exceptions=True)

            metrics.end_time = datetime.utcnow()

            logger.info(
                f"Batch processing {batch_id} completed: "
                f"processed={metrics.processed_count}, "
                f"success={metrics.success_count}, "
                f"failed={metrics.failure_count}, "
                f"skipped={metrics.skipped_count}, "
                f"duration={metrics.duration:.2f}s, "
                f"throughput={metrics.throughput:.2f} tx/s"
            )

            return metrics

        except Exception as e:
            metrics.end_time = datetime.utcnow()
            error_info = {
                "error_type": type(e).__name__,
                "error_message": str(e),
                "batch_id": batch_id,
                "timestamp": datetime.utcnow().isoformat(),
            }
            metrics.errors.append(error_info)

            logger.error(f"Batch processing {batch_id} failed: {e}", exc_info=True)
            raise

        finally:
            self._active_batches.discard(batch_id)

    async def _read_unprocessed_transactions(
        self, client_id: Optional[str] = None, limit: Optional[int] = None
    ) -> List[ExternalTransaction]:
        """Read unprocessed transactions from external database"""
        try:
            async with get_async_external_session() as session:
                query = session.query(ExternalTransaction).filter(
                    and_(
                        ExternalTransaction.status == "completed",
                        not ExternalTransaction.processed,
                    )
                )

                if client_id:
                    query = query.filter(ExternalTransaction.client_id == client_id)

                query = query.order_by(ExternalTransaction.transaction_date.asc())

                if limit:
                    query = query.limit(limit)

                result = await query.all()

                logger.debug(
                    f"Read {len(result)} unprocessed transactions from external database"
                )
                return result

        except Exception as e:
            logger.error(f"Failed to read unprocessed transactions: {e}")
            raise ExternalDatabaseError(f"Failed to read transactions: {e}") from e

    async def _group_transactions_by_client(
        self, transactions: List[ExternalTransaction]
    ) -> Dict[str, List[ExternalTransaction]]:
        """Group transactions by client_id for efficient processing"""
        client_groups = {}

        for transaction in transactions:
            client_id = transaction.client_id
            if client_id not in client_groups:
                client_groups[client_id] = []
            client_groups[client_id].append(transaction)

        logger.debug(
            f"Grouped {len(transactions)} transactions into {len(client_groups)} client groups"
        )
        return client_groups

    async def _load_client_contexts(
        self, client_groups: Dict[str, List[ExternalTransaction]]
    ) -> Dict[str, ClientProcessingContext]:
        """Load client policies and interpreted rules for all clients"""
        client_contexts = {}

        try:
            async with get_async_local_session() as session:
                # Load all client policies and rules in bulk
                client_ids = list(client_groups.keys())

                # Load active policies for all clients
                policies_query = (
                    session.query(ClientPolicy)
                    .filter(
                        and_(
                            ClientPolicy.client_id.in_(client_ids),
                            ClientPolicy.active,
                        )
                    )
                    .options(selectinload(ClientPolicy.interpreted_rules))
                )

                policies = await policies_query.all()
                policies_by_client = {p.client_id: p for p in policies}

                # Load validated interpreted rules for all clients
                rules_query = (
                    session.query(InterpretedRule)
                    .filter(
                        and_(
                            InterpretedRule.client_id.in_(client_ids),
                            InterpretedRule.validation_status == "validated",
                        )
                    )
                    .order_by(
                        InterpretedRule.policy_version.desc(),
                        InterpretedRule.last_interpreted.desc(),
                    )
                )

                rules = await rules_query.all()

                # Get latest validated rule for each client
                rules_by_client = {}
                for rule in rules:
                    if rule.client_id not in rules_by_client:
                        rules_by_client[rule.client_id] = rule

                # Create contexts for all clients
                for client_id, transactions in client_groups.items():
                    policy = policies_by_client.get(client_id)
                    rule = rules_by_client.get(client_id)

                    context = ClientProcessingContext(
                        client_id=client_id,
                        policy=policy,
                        interpreted_rule=rule,
                        transactions=transactions,
                    )

                    client_contexts[client_id] = context

                    if not context.has_valid_policy:
                        logger.warning(
                            f"Client {client_id} has invalid policy/rules: {context.skip_reason}"
                        )

                logger.debug(f"Loaded contexts for {len(client_contexts)} clients")
                return client_contexts

        except Exception as e:
            logger.error(f"Failed to load client contexts: {e}")
            raise DatabaseConnectionError(f"Failed to load client data: {e}") from e

    async def _process_client_transactions_with_semaphore(
        self,
        semaphore: asyncio.Semaphore,
        client_context: ClientProcessingContext,
        metrics: ProcessingMetrics,
    ) -> None:
        """Process transactions for a single client with concurrency control"""
        async with semaphore:
            await self._process_client_transactions(client_context, metrics)

    async def _process_client_transactions(
        self, client_context: ClientProcessingContext, metrics: ProcessingMetrics
    ) -> None:
        """Process all transactions for a single client"""
        client_id = client_context.client_id
        transactions = client_context.transactions

        logger.debug(
            f"Processing {len(transactions)} transactions for client {client_id}"
        )

        # Check if client has valid policy and rules
        if not client_context.has_valid_policy:
            # Skip all transactions for this client
            for transaction in transactions:
                result = ProcessingResult(
                    transaction_id=transaction.transaction_id,
                    client_id=client_id,
                    success=False,
                    skipped=True,
                    skip_reason=client_context.skip_reason,
                )

                await self._log_processing_result(result)
                metrics.skipped_count += 1
                metrics.processed_count += 1

            logger.warning(
                f"Skipped {len(transactions)} transactions for client {client_id}: "
                f"{client_context.skip_reason}"
            )
            return

        # Process transactions individually with error isolation
        for transaction in transactions:
            try:
                result = await self._process_single_transaction(
                    transaction, client_context
                )

                await self._log_processing_result(result)

                if result.success:
                    metrics.success_count += 1
                elif result.skipped:
                    metrics.skipped_count += 1
                else:
                    metrics.failure_count += 1
                    metrics.errors.append(
                        {
                            "transaction_id": result.transaction_id,
                            "client_id": result.client_id,
                            "error_type": result.error_type,
                            "error_message": result.error_message,
                            "timestamp": datetime.utcnow().isoformat(),
                        }
                    )

                metrics.processed_count += 1

            except Exception as e:
                # Log unexpected errors but continue processing other transactions
                error_result = ProcessingResult(
                    transaction_id=transaction.transaction_id,
                    client_id=client_id,
                    success=False,
                    error_message=str(e),
                    error_type=type(e).__name__,
                )

                await self._log_processing_result(error_result)

                metrics.failure_count += 1
                metrics.processed_count += 1
                metrics.errors.append(
                    {
                        "transaction_id": transaction.transaction_id,
                        "client_id": client_id,
                        "error_type": type(e).__name__,
                        "error_message": str(e),
                        "timestamp": datetime.utcnow().isoformat(),
                    }
                )

                logger.error(
                    f"Unexpected error processing transaction {transaction.transaction_id}: {e}"
                )

    async def _process_single_transaction(
        self, transaction: ExternalTransaction, client_context: ClientProcessingContext
    ) -> ProcessingResult:
        """Process a single transaction through the complete pipeline"""
        start_time = time.time()

        try:
            # Validate transaction
            validation_result = await self._validate_transaction(
                transaction, client_context
            )
            if not validation_result["is_valid"]:
                return ProcessingResult(
                    transaction_id=transaction.transaction_id,
                    client_id=transaction.client_id,
                    success=False,
                    error_message="; ".join(validation_result["errors"]),
                    error_type="ValidationError",
                    processing_duration=time.time() - start_time,
                )

            # Apply billing rules and calculate invoice
            calculation_result = await self._calculate_invoice(
                transaction, client_context
            )

            # Create invoice preview
            invoice_preview = await self._create_invoice_preview(
                transaction, client_context, calculation_result
            )

            # Mark transaction as processed
            await self._mark_transaction_processed(
                transaction, invoice_preview.invoice_number
            )

            return ProcessingResult(
                transaction_id=transaction.transaction_id,
                client_id=transaction.client_id,
                success=True,
                invoice_preview_id=str(invoice_preview.preview_id),
                processing_duration=time.time() - start_time,
            )

        except Exception as e:
            return ProcessingResult(
                transaction_id=transaction.transaction_id,
                client_id=transaction.client_id,
                success=False,
                error_message=str(e),
                error_type=type(e).__name__,
                processing_duration=time.time() - start_time,
            )

    async def _validate_transaction(
        self, transaction: ExternalTransaction, client_context: ClientProcessingContext
    ) -> Dict[str, Any]:
        """Validate transaction for processing"""
        errors = []
        warnings = []

        # Basic structural validation
        if not transaction.transaction_id:
            errors.append("Missing transaction_id")

        if not transaction.client_id:
            errors.append("Missing client_id")

        if transaction.amount <= 0:
            errors.append("Transaction amount must be positive")

        if not transaction.currency:
            errors.append("Missing currency")

        if not transaction.transaction_date:
            errors.append("Missing transaction_date")

        # Business validation
        if transaction.status != "completed":
            errors.append(
                f"Transaction status is '{transaction.status}', expected 'completed'"
            )

        if transaction.processed:
            errors.append("Transaction is already processed")

        # Date validation
        if transaction.transaction_date:
            days_old = (datetime.utcnow().date() - transaction.transaction_date).days
            if days_old > 365:  # More than 1 year old
                warnings.append(f"Transaction is {days_old} days old")
            elif days_old < 0:  # Future date
                errors.append("Transaction date is in the future")

        # Currency validation
        if client_context.policy and transaction.currency != "USD":
            # For now, we only support USD
            warnings.append(f"Non-USD currency: {transaction.currency}")

        return {"is_valid": len(errors) == 0, "errors": errors, "warnings": warnings}

    async def _calculate_invoice(
        self, transaction: ExternalTransaction, client_context: ClientProcessingContext
    ) -> Dict[str, Any]:
        """Apply billing rules and calculate invoice amounts"""
        # This is a simplified calculation engine
        # In a real implementation, this would use the InvoiceCalculationEngine

        interpreted_rule = client_context.interpreted_rule
        parsed_rules = interpreted_rule.get_parsed_rules()

        line_items = []
        subtotal = Decimal("0.00")

        # Apply per-transaction charges
        if "per_transaction" in parsed_rules:
            per_tx_rule = parsed_rules["per_transaction"]
            rate = Decimal(str(per_tx_rule.get("rate", "0.00")))
            description = per_tx_rule.get("description", "Per-transaction fee")

            line_items.append(
                {
                    "description": description,
                    "quantity": 1,
                    "rate": float(rate),
                    "amount": float(rate),
                }
            )
            subtotal += rate

        # Apply fixed charges
        if "fixed_charge" in parsed_rules:
            fixed_rule = parsed_rules["fixed_charge"]
            amount = Decimal(str(fixed_rule.get("amount", "0.00")))
            description = fixed_rule.get("description", "Fixed charge")

            line_items.append(
                {
                    "description": description,
                    "quantity": 1,
                    "rate": float(amount),
                    "amount": float(amount),
                }
            )
            subtotal += amount

        # Apply percentage-based charges on transaction amount
        if "percentage_charge" in parsed_rules:
            pct_rule = parsed_rules["percentage_charge"]
            percentage = Decimal(str(pct_rule.get("percentage", "0.00")))
            description = pct_rule.get("description", "Percentage-based charge")

            charge_amount = transaction.amount * (percentage / 100)

            line_items.append(
                {
                    "description": description,
                    "quantity": 1,
                    "rate": float(charge_amount),
                    "amount": float(charge_amount),
                }
            )
            subtotal += charge_amount

        # Apply discounts
        discount_amount = Decimal("0.00")
        if "discount" in parsed_rules:
            discount_rule = parsed_rules["discount"]
            discount_pct = Decimal(str(discount_rule.get("percentage", "0.00")))
            threshold = Decimal(str(discount_rule.get("threshold", "0.00")))

            if subtotal >= threshold:
                discount_amount = subtotal * (discount_pct / 100)

        total_amount = subtotal - discount_amount

        return {
            "line_items": line_items,
            "subtotal": float(subtotal),
            "discount_amount": float(discount_amount),
            "tax_amount": 0.00,  # No tax calculation for now
            "total_amount": float(total_amount),
            "calculation_details": {
                "applied_rules": list(parsed_rules.keys()),
                "transaction_amount": float(transaction.amount),
                "currency": transaction.currency,
            },
            "applied_policy_snapshot": {
                "policy_id": client_context.policy.id,
                "policy_version": client_context.policy.version,
                "rule_id": interpreted_rule.id,
                "confidence_score": float(interpreted_rule.confidence_score or 0),
            },
        }

    async def _create_invoice_preview(
        self,
        transaction: ExternalTransaction,
        client_context: ClientProcessingContext,
        calculation_result: Dict[str, Any],
    ) -> InvoicePreview:
        """Create invoice preview from calculation result"""
        try:
            async with get_async_local_session() as session:
                # Generate invoice number
                invoice_number = await self._generate_invoice_number(
                    session, transaction.client_id
                )

                # Create invoice preview
                invoice_preview = InvoicePreview(
                    client_id=transaction.client_id,
                    policy_id=client_context.policy.id,
                    interpreted_rule_id=client_context.interpreted_rule.id,
                    invoice_number=invoice_number,
                    invoice_date=datetime.utcnow().date(),
                    due_date=datetime.utcnow().date() + timedelta(days=30),
                    status=InvoiceStatus.DRAFT,
                    line_items=calculation_result["line_items"],
                    calculation_details=calculation_result["calculation_details"],
                    applied_policy=calculation_result["applied_policy_snapshot"],
                    subtotal=Decimal(str(calculation_result["subtotal"])),
                    discount_amount=Decimal(str(calculation_result["discount_amount"])),
                    tax_amount=Decimal(str(calculation_result["tax_amount"])),
                    total_amount=Decimal(str(calculation_result["total_amount"])),
                    currency=transaction.currency,
                    notes=f"Generated from transaction {transaction.transaction_id}",
                    metadata={
                        "source_transaction_id": transaction.transaction_id,
                        "processing_timestamp": datetime.utcnow().isoformat(),
                    },
                )

                session.add(invoice_preview)
                await session.flush()
                await session.refresh(invoice_preview)

                logger.debug(
                    f"Created invoice preview {invoice_preview.invoice_number} "
                    f"for transaction {transaction.transaction_id}"
                )

                return invoice_preview

        except Exception as e:
            logger.error(
                f"Failed to create invoice preview for transaction {transaction.transaction_id}: {e}"
            )
            raise DatabaseConnectionError(
                f"Failed to create invoice preview: {e}"
            ) from e

    async def _generate_invoice_number(self, session, client_id: str) -> str:
        """Generate unique invoice number for client"""
        # Get the latest invoice number for this client
        latest_query = (
            session.query(InvoicePreview)
            .filter(InvoicePreview.client_id == client_id)
            .order_by(InvoicePreview.created_at.desc())
        )

        latest = await latest_query.first()

        if latest and latest.invoice_number:
            # Extract number from format like "INV-CLIENT123-001"
            try:
                parts = latest.invoice_number.split("-")
                if len(parts) >= 3:
                    last_num = int(parts[-1])
                    new_num = last_num + 1
                else:
                    new_num = 1
            except (ValueError, IndexError):
                new_num = 1
        else:
            new_num = 1

        return f"INV-{client_id}-{new_num:03d}"

    async def _mark_transaction_processed(
        self, transaction: ExternalTransaction, invoice_number: str
    ) -> None:
        """Mark transaction as processed in external database"""
        try:
            async with get_async_external_session() as session:
                # Update transaction status
                await session.execute(
                    text("""
                        UPDATE rulepolicyexecutions 
                        SET processed = true, 
                            processing_date = :processing_date,
                            invoice_id = :invoice_id
                        WHERE transaction_id = :transaction_id
                    """),
                    {
                        "processing_date": datetime.utcnow(),
                        "invoice_id": invoice_number,
                        "transaction_id": transaction.transaction_id,
                    },
                )

                logger.debug(
                    f"Marked transaction {transaction.transaction_id} as processed"
                )

        except Exception as e:
            logger.error(
                f"Failed to mark transaction {transaction.transaction_id} as processed: {e}"
            )
            raise ExternalDatabaseError(
                f"Failed to update transaction status: {e}"
            ) from e

    async def _log_processing_result(self, result: ProcessingResult) -> None:
        """Log processing result to ProcessingLog table"""
        try:
            async with get_async_external_session() as session:
                # Determine processing status
                if result.skipped:
                    status = "skipped"
                elif result.success:
                    status = "completed"
                else:
                    status = "failed"

                # Create processing log entry
                log_entry = ProcessingLog(
                    transaction_id=result.transaction_id,
                    client_id=result.client_id,
                    processing_status=status,
                    processing_details={
                        "invoice_preview_id": result.invoice_preview_id,
                        "skip_reason": result.skip_reason,
                        "processing_duration": result.processing_duration,
                    },
                    error_message=result.error_message,
                    invoice_id=result.invoice_preview_id,
                    attempt_number=1,
                    processing_duration=Decimal(str(result.processing_duration or 0)),
                )

                session.add(log_entry)
                await session.flush()

        except Exception as e:
            # Don't fail the main processing for logging errors
            logger.warning(
                f"Failed to log processing result for transaction {result.transaction_id}: {e}"
            )

    def get_active_batches(self) -> List[str]:
        """Get list of currently active batch IDs"""
        return list(self._active_batches)

    def get_batch_metrics(self, batch_id: str) -> Optional[ProcessingMetrics]:
        """Get metrics for a specific batch"""
        return self._processing_stats.get(batch_id)

    def get_processing_statistics(self) -> Dict[str, Any]:
        """Get overall processing statistics"""
        total_batches = len(self._processing_stats)
        if total_batches == 0:
            return {
                "total_batches": 0,
                "active_batches": len(self._active_batches),
                "total_transactions_processed": 0,
                "average_success_rate": 0.0,
                "average_throughput": 0.0,
            }

        completed_metrics = [m for m in self._processing_stats.values() if m.end_time]

        total_transactions = sum(m.processed_count for m in completed_metrics)
        total_success = sum(m.success_count for m in completed_metrics)

        success_rates = [
            m.success_rate for m in completed_metrics if m.processed_count > 0
        ]
        throughputs = [m.throughput for m in completed_metrics if m.throughput]

        return {
            "total_batches": total_batches,
            "completed_batches": len(completed_metrics),
            "active_batches": len(self._active_batches),
            "total_transactions_processed": total_transactions,
            "total_successful_transactions": total_success,
            "overall_success_rate": (total_success / total_transactions * 100)
            if total_transactions > 0
            else 0.0,
            "average_success_rate": sum(success_rates) / len(success_rates)
            if success_rates
            else 0.0,
            "average_throughput": sum(throughputs) / len(throughputs)
            if throughputs
            else 0.0,
            "recent_batches": [
                m.to_dict() for m in list(self._processing_stats.values())[-10:]
            ],
        }

    async def health_check(self) -> Dict[str, Any]:
        """Perform health check on transaction processor"""
        try:
            # Test external database connectivity
            async with get_async_external_session() as session:
                await session.execute(text("SELECT 1"))
            external_db_status = "healthy"

        except Exception as e:
            external_db_status = f"unhealthy: {e}"

        try:
            # Test local database connectivity
            async with get_async_local_session() as session:
                await session.execute(text("SELECT 1"))
            local_db_status = "healthy"

        except Exception as e:
            local_db_status = f"unhealthy: {e}"

        return {
            "processor_status": "healthy",
            "external_database": external_db_status,
            "local_database": local_db_status,
            "active_batches": len(self._active_batches),
            "configuration": {
                "batch_size": self.batch_size,
                "max_workers": self.max_workers,
                "processing_timeout": self.processing_timeout,
            },
            "timestamp": datetime.utcnow().isoformat(),
        }


# Global processor instance
transaction_processor = TransactionProcessor()


# Export main classes and functions
__all__ = [
    "TransactionProcessor",
    "ProcessingMetrics",
    "ProcessingResult",
    "ClientProcessingContext",
    "transaction_processor",
]
