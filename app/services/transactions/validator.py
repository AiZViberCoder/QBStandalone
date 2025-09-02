"""
Comprehensive transaction validation service with business and structural validation rules.

This module provides the TransactionValidator class that validates external transactions
before they enter the invoice calculation engine. It includes structural validation,
business rule validation, and batch processing capabilities with detailed error reporting.
"""

import asyncio
import json
import logging
import re
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation
from enum import Enum
from typing import Any, Dict, List, Optional, Set

from app.config.settings import settings
from app.database.connection import (
    get_async_external_session,
    get_async_local_session,
)
from app.database.repositories import (
    client_policy_repo,
    interpreted_rule_repo,
)
from app.models.client_policies import ClientPolicy
from app.models.external_transactions import ExternalTransaction
from app.models.interpreted_rules import InterpretedRule

# Configure logging
logger = logging.getLogger(__name__)


class ValidationErrorType(str, Enum):
    """Enumeration for validation error types"""

    STRUCTURAL = "structural"
    BUSINESS = "business"
    SYSTEM = "system"


class ValidationSeverity(str, Enum):
    """Enumeration for validation severity levels"""

    ERROR = "error"
    WARNING = "warning"
    INFO = "info"


@dataclass
class ValidationError:
    """Represents a single validation error with detailed information"""

    error_code: str
    field_name: Optional[str]
    message: str
    severity: ValidationSeverity
    error_type: ValidationErrorType
    details: Optional[Dict[str, Any]] = None

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary representation"""
        return {
            "error_code": self.error_code,
            "field_name": self.field_name,
            "message": self.message,
            "severity": self.severity.value,
            "error_type": self.error_type.value,
            "details": self.details or {},
        }


@dataclass
class ValidationResult:
    """Result of transaction validation with detailed error information"""

    is_valid: bool
    transaction_id: Optional[str] = None
    errors: List[ValidationError] = field(default_factory=list)
    warnings: List[ValidationError] = field(default_factory=list)
    validation_duration: Optional[float] = None

    def add_error(
        self,
        error_code: str,
        message: str,
        field_name: str = None,
        error_type: ValidationErrorType = ValidationErrorType.STRUCTURAL,
        details: Dict[str, Any] = None,
    ) -> None:
        """Add an error to the validation result"""
        error = ValidationError(
            error_code=error_code,
            field_name=field_name,
            message=message,
            severity=ValidationSeverity.ERROR,
            error_type=error_type,
            details=details,
        )
        self.errors.append(error)
        self.is_valid = False

    def add_warning(
        self,
        error_code: str,
        message: str,
        field_name: str = None,
        error_type: ValidationErrorType = ValidationErrorType.BUSINESS,
        details: Dict[str, Any] = None,
    ) -> None:
        """Add a warning to the validation result"""
        warning = ValidationError(
            error_code=error_code,
            field_name=field_name,
            message=message,
            severity=ValidationSeverity.WARNING,
            error_type=error_type,
            details=details,
        )
        self.warnings.append(warning)

    def has_errors(self) -> bool:
        """Check if validation has any errors"""
        return len(self.errors) > 0

    def has_warnings(self) -> bool:
        """Check if validation has any warnings"""
        return len(self.warnings) > 0

    def get_error_count(self) -> int:
        """Get total number of errors"""
        return len(self.errors)

    def get_warning_count(self) -> int:
        """Get total number of warnings"""
        return len(self.warnings)

    def get_errors_by_type(
        self, error_type: ValidationErrorType
    ) -> List[ValidationError]:
        """Get errors filtered by type"""
        return [error for error in self.errors if error.error_type == error_type]

    def get_errors_by_field(self, field_name: str) -> List[ValidationError]:
        """Get errors for a specific field"""
        return [error for error in self.errors if error.field_name == field_name]

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary representation"""
        return {
            "is_valid": self.is_valid,
            "transaction_id": self.transaction_id,
            "error_count": self.get_error_count(),
            "warning_count": self.get_warning_count(),
            "errors": [error.to_dict() for error in self.errors],
            "warnings": [warning.to_dict() for warning in self.warnings],
            "validation_duration": self.validation_duration,
        }


@dataclass
class BatchValidationResult:
    """Result of batch validation with summary statistics"""

    total_transactions: int
    valid_transactions: int
    invalid_transactions: int
    validation_results: List[ValidationResult] = field(default_factory=list)
    duplicate_transaction_ids: Set[str] = field(default_factory=set)
    batch_duration: Optional[float] = None

    @property
    def success_rate(self) -> float:
        """Calculate validation success rate"""
        if self.total_transactions == 0:
            return 0.0
        return self.valid_transactions / self.total_transactions

    @property
    def error_rate(self) -> float:
        """Calculate validation error rate"""
        return 1.0 - self.success_rate

    def get_failed_transaction_ids(self) -> List[str]:
        """Get list of transaction IDs that failed validation"""
        failed_ids = []
        for result in self.validation_results:
            if not result.is_valid and result.transaction_id:
                failed_ids.append(result.transaction_id)
        return failed_ids

    def get_errors_by_type(
        self, error_type: ValidationErrorType
    ) -> List[ValidationError]:
        """Get all errors of a specific type across all transactions"""
        errors = []
        for result in self.validation_results:
            errors.extend(result.get_errors_by_type(error_type))
        return errors

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary representation"""
        return {
            "total_transactions": self.total_transactions,
            "valid_transactions": self.valid_transactions,
            "invalid_transactions": self.invalid_transactions,
            "success_rate": self.success_rate,
            "error_rate": self.error_rate,
            "duplicate_transaction_ids": list(self.duplicate_transaction_ids),
            "validation_results": [
                result.to_dict() for result in self.validation_results
            ],
            "batch_duration": self.batch_duration,
        }


class TransactionValidator:
    """
    Comprehensive transaction validator with structural and business validation.

    This class provides validation methods for external transactions before they
    enter the invoice calculation engine. It supports both synchronous and
    asynchronous validation with detailed error reporting.
    """

    def __init__(self):
        """Initialize the transaction validator"""
        self.client_policy_repo = client_policy_repo
        self.interpreted_rule_repo = interpreted_rule_repo

        # Validation configuration
        self.max_transaction_age_days = 365  # 1 year
        self.max_future_days = 30  # 30 days in future
        self.min_amount = Decimal("0.01")
        self.max_amount = Decimal("1000000.00")  # 1 million
        self.valid_currencies = {"USD", "EUR", "GBP", "CAD", "AUD"}
        self.valid_statuses = {"completed", "pending", "failed", "cancelled"}

        # Regex patterns for validation
        self.transaction_id_pattern = re.compile(r"^[A-Za-z0-9_-]{1,100}$")
        self.client_id_pattern = re.compile(r"^[A-Za-z0-9_-]{1,100}$")
        self.currency_pattern = re.compile(r"^[A-Z]{3}$")

        # Cache for frequently accessed data
        self._client_policy_cache: Dict[str, Optional[ClientPolicy]] = {}
        self._interpreted_rule_cache: Dict[str, Optional[InterpretedRule]] = {}
        self._processed_transaction_cache: Set[str] = set()

    def validate_transaction_structure(
        self, transaction: ExternalTransaction
    ) -> ValidationResult:
        """
        Validate the structural integrity of a transaction.

        Args:
            transaction: ExternalTransaction instance to validate

        Returns:
            ValidationResult with structural validation results
        """
        start_time = datetime.utcnow()
        result = ValidationResult(
            is_valid=True, transaction_id=transaction.transaction_id
        )

        try:
            # Validate transaction_id
            self._validate_transaction_id(transaction, result)

            # Validate client_id
            self._validate_client_id(transaction, result)

            # Validate amount
            self._validate_amount(transaction, result)

            # Validate currency
            self._validate_currency(transaction, result)

            # Validate dates
            self._validate_dates(transaction, result)

            # Validate status
            self._validate_status(transaction, result)

            # Validate metadata structure
            self._validate_metadata_structure(transaction, result)

            # Validate reference number format
            self._validate_reference_number(transaction, result)

        except Exception as e:
            logger.error(
                f"Unexpected error during structural validation of transaction {transaction.transaction_id}: {e}"
            )
            result.add_error(
                error_code="VALIDATION_SYSTEM_ERROR",
                message=f"System error during validation: {str(e)}",
                error_type=ValidationErrorType.SYSTEM,
            )

        # Calculate validation duration
        end_time = datetime.utcnow()
        result.validation_duration = (end_time - start_time).total_seconds()

        return result

    def validate_business_rules(
        self,
        transaction: ExternalTransaction,
        client_policy: Optional[ClientPolicy] = None,
    ) -> ValidationResult:
        """
        Validate business rules for a transaction.

        Args:
            transaction: ExternalTransaction instance to validate
            client_policy: Optional ClientPolicy to use for validation

        Returns:
            ValidationResult with business validation results
        """
        start_time = datetime.utcnow()
        result = ValidationResult(
            is_valid=True, transaction_id=transaction.transaction_id
        )

        try:
            # Validate transaction status and processing state
            self._validate_transaction_processing_state(transaction, result)

            # Validate transaction date range
            self._validate_transaction_date_range(transaction, result)

            # Get or validate client policy
            if client_policy is None:
                client_policy = self._get_client_policy(transaction.client_id)

            if client_policy is None:
                result.add_error(
                    error_code="CLIENT_POLICY_NOT_FOUND",
                    message=f"No active policy found for client {transaction.client_id}",
                    field_name="client_id",
                    error_type=ValidationErrorType.BUSINESS,
                )
            else:
                # Validate client policy requirements
                self._validate_client_policy_requirements(
                    transaction, client_policy, result
                )

                # Validate interpreted rules
                self._validate_interpreted_rules(transaction, client_policy, result)

            # Validate amount bounds for client
            self._validate_amount_bounds(transaction, client_policy, result)

            # Check for duplicate processing
            self._validate_duplicate_processing(transaction, result)

        except Exception as e:
            logger.error(
                f"Unexpected error during business validation of transaction {transaction.transaction_id}: {e}"
            )
            result.add_error(
                error_code="VALIDATION_SYSTEM_ERROR",
                message=f"System error during business validation: {str(e)}",
                error_type=ValidationErrorType.SYSTEM,
            )

        # Calculate validation duration
        end_time = datetime.utcnow()
        result.validation_duration = (end_time - start_time).total_seconds()

        return result

    async def validate_transaction_batch_async(
        self, transactions: List[ExternalTransaction]
    ) -> BatchValidationResult:
        """
        Validate multiple transactions efficiently with async processing.

        Args:
            transactions: List of ExternalTransaction instances to validate

        Returns:
            BatchValidationResult with batch validation results
        """
        start_time = datetime.utcnow()
        batch_result = BatchValidationResult(
            total_transactions=len(transactions),
            valid_transactions=0,
            invalid_transactions=0,
        )

        if not transactions:
            batch_result.batch_duration = 0.0
            return batch_result

        try:
            # Detect duplicate transaction IDs within batch
            transaction_ids = [t.transaction_id for t in transactions]
            seen_ids = set()
            for tid in transaction_ids:
                if tid in seen_ids:
                    batch_result.duplicate_transaction_ids.add(tid)
                seen_ids.add(tid)

            # Pre-load client policies and rules for efficiency
            client_ids = {t.client_id for t in transactions}
            await self._preload_validation_data_async(client_ids)

            # Create validation tasks
            validation_tasks = []
            for transaction in transactions:
                task = self._validate_single_transaction_async(transaction)
                validation_tasks.append(task)

            # Execute validations in parallel with concurrency limit
            max_concurrent = min(settings.app.max_workers, len(validation_tasks))
            semaphore = asyncio.Semaphore(max_concurrent)

            async def bounded_validation(task):
                async with semaphore:
                    return await task

            bounded_tasks = [bounded_validation(task) for task in validation_tasks]
            validation_results = await asyncio.gather(
                *bounded_tasks, return_exceptions=True
            )

            # Process results
            for i, result in enumerate(validation_results):
                if isinstance(result, Exception):
                    # Handle validation exceptions
                    error_result = ValidationResult(
                        is_valid=False, transaction_id=transactions[i].transaction_id
                    )
                    error_result.add_error(
                        error_code="VALIDATION_EXCEPTION",
                        message=f"Validation exception: {str(result)}",
                        error_type=ValidationErrorType.SYSTEM,
                    )
                    batch_result.validation_results.append(error_result)
                    batch_result.invalid_transactions += 1
                else:
                    batch_result.validation_results.append(result)
                    if result.is_valid:
                        batch_result.valid_transactions += 1
                    else:
                        batch_result.invalid_transactions += 1

            # Cross-reference with existing processed transactions
            await self._validate_batch_against_processed_async(
                transactions, batch_result
            )

        except Exception as e:
            logger.error(f"Unexpected error during batch validation: {e}")
            # Mark all transactions as invalid due to system error
            for transaction in transactions:
                error_result = ValidationResult(
                    is_valid=False, transaction_id=transaction.transaction_id
                )
                error_result.add_error(
                    error_code="BATCH_VALIDATION_SYSTEM_ERROR",
                    message=f"System error during batch validation: {str(e)}",
                    error_type=ValidationErrorType.SYSTEM,
                )
                batch_result.validation_results.append(error_result)

            batch_result.invalid_transactions = len(transactions)
            batch_result.valid_transactions = 0

        # Calculate batch duration
        end_time = datetime.utcnow()
        batch_result.batch_duration = (end_time - start_time).total_seconds()

        logger.info(
            f"Batch validation completed: {batch_result.valid_transactions}/{batch_result.total_transactions} valid "
            f"({batch_result.success_rate:.2%} success rate) in {batch_result.batch_duration:.2f}s"
        )

        return batch_result

    async def _validate_single_transaction_async(
        self, transaction: ExternalTransaction
    ) -> ValidationResult:
        """Validate a single transaction asynchronously"""
        # Perform structural validation (synchronous)
        structural_result = self.validate_transaction_structure(transaction)

        # If structural validation fails, return early
        if not structural_result.is_valid:
            return structural_result

        # Perform business validation (may involve async database calls)
        business_result = await self._validate_business_rules_async(transaction)

        # Combine results
        combined_result = ValidationResult(
            is_valid=structural_result.is_valid and business_result.is_valid,
            transaction_id=transaction.transaction_id,
        )
        combined_result.errors.extend(structural_result.errors)
        combined_result.errors.extend(business_result.errors)
        combined_result.warnings.extend(structural_result.warnings)
        combined_result.warnings.extend(business_result.warnings)

        return combined_result

    async def _validate_business_rules_async(
        self, transaction: ExternalTransaction
    ) -> ValidationResult:
        """Async version of business rules validation"""
        start_time = datetime.utcnow()
        result = ValidationResult(
            is_valid=True, transaction_id=transaction.transaction_id
        )

        try:
            # Validate transaction status and processing state
            self._validate_transaction_processing_state(transaction, result)

            # Validate transaction date range
            self._validate_transaction_date_range(transaction, result)

            # Get client policy asynchronously
            client_policy = await self._get_client_policy_async(transaction.client_id)

            if client_policy is None:
                result.add_error(
                    error_code="CLIENT_POLICY_NOT_FOUND",
                    message=f"No active policy found for client {transaction.client_id}",
                    field_name="client_id",
                    error_type=ValidationErrorType.BUSINESS,
                )
            else:
                # Validate client policy requirements
                self._validate_client_policy_requirements(
                    transaction, client_policy, result
                )

                # Validate interpreted rules asynchronously
                await self._validate_interpreted_rules_async(
                    transaction, client_policy, result
                )

            # Validate amount bounds for client
            self._validate_amount_bounds(transaction, client_policy, result)

            # Check for duplicate processing asynchronously
            await self._validate_duplicate_processing_async(transaction, result)

        except Exception as e:
            logger.error(
                f"Unexpected error during async business validation of transaction {transaction.transaction_id}: {e}"
            )
            result.add_error(
                error_code="VALIDATION_SYSTEM_ERROR",
                message=f"System error during async business validation: {str(e)}",
                error_type=ValidationErrorType.SYSTEM,
            )

        # Calculate validation duration
        end_time = datetime.utcnow()
        result.validation_duration = (end_time - start_time).total_seconds()

        return result

    # Structural validation helper methods
    def _validate_transaction_id(
        self, transaction: ExternalTransaction, result: ValidationResult
    ) -> None:
        """Validate transaction ID format and presence"""
        if not transaction.transaction_id:
            result.add_error(
                error_code="TRANSACTION_ID_MISSING",
                message="Transaction ID is required",
                field_name="transaction_id",
            )
            return

        if not self.transaction_id_pattern.match(transaction.transaction_id):
            result.add_error(
                error_code="TRANSACTION_ID_INVALID_FORMAT",
                message="Transaction ID contains invalid characters or exceeds length limit",
                field_name="transaction_id",
                details={"pattern": self.transaction_id_pattern.pattern},
            )

    def _validate_client_id(
        self, transaction: ExternalTransaction, result: ValidationResult
    ) -> None:
        """Validate client ID format and presence"""
        if not transaction.client_id:
            result.add_error(
                error_code="CLIENT_ID_MISSING",
                message="Client ID is required",
                field_name="client_id",
            )
            return

        if not self.client_id_pattern.match(transaction.client_id):
            result.add_error(
                error_code="CLIENT_ID_INVALID_FORMAT",
                message="Client ID contains invalid characters or exceeds length limit",
                field_name="client_id",
                details={"pattern": self.client_id_pattern.pattern},
            )

    def _validate_amount(
        self, transaction: ExternalTransaction, result: ValidationResult
    ) -> None:
        """Validate transaction amount"""
        if transaction.amount is None:
            result.add_error(
                error_code="AMOUNT_MISSING",
                message="Transaction amount is required",
                field_name="amount",
            )
            return

        try:
            amount = Decimal(str(transaction.amount))
            if amount < 0:
                result.add_error(
                    error_code="AMOUNT_NEGATIVE",
                    message="Transaction amount cannot be negative",
                    field_name="amount",
                    details={"amount": str(amount)},
                )
            elif amount == 0:
                result.add_warning(
                    error_code="AMOUNT_ZERO",
                    message="Transaction amount is zero",
                    field_name="amount",
                    details={"amount": str(amount)},
                )
        except (InvalidOperation, ValueError) as e:
            result.add_error(
                error_code="AMOUNT_INVALID_FORMAT",
                message=f"Transaction amount has invalid format: {str(e)}",
                field_name="amount",
            )

    def _validate_currency(
        self, transaction: ExternalTransaction, result: ValidationResult
    ) -> None:
        """Validate currency code"""
        if not transaction.currency:
            result.add_error(
                error_code="CURRENCY_MISSING",
                message="Currency code is required",
                field_name="currency",
            )
            return

        if not self.currency_pattern.match(transaction.currency):
            result.add_error(
                error_code="CURRENCY_INVALID_FORMAT",
                message="Currency code must be 3 uppercase letters",
                field_name="currency",
                details={"currency": transaction.currency},
            )
            return

        if transaction.currency not in self.valid_currencies:
            result.add_warning(
                error_code="CURRENCY_NOT_SUPPORTED",
                message=f"Currency {transaction.currency} is not in the list of commonly supported currencies",
                field_name="currency",
                details={
                    "currency": transaction.currency,
                    "supported_currencies": list(self.valid_currencies),
                },
            )

    def _validate_dates(
        self, transaction: ExternalTransaction, result: ValidationResult
    ) -> None:
        """Validate transaction dates"""
        if not transaction.transaction_date:
            result.add_error(
                error_code="TRANSACTION_DATE_MISSING",
                message="Transaction date is required",
                field_name="transaction_date",
            )
            return

        try:
            if isinstance(transaction.transaction_date, str):
                # Try to parse string date
                transaction_date = datetime.strptime(
                    transaction.transaction_date, "%Y-%m-%d"
                ).date()
            else:
                transaction_date = transaction.transaction_date

            today = date.today()

            # Check if date is too far in the past
            max_age = timedelta(days=self.max_transaction_age_days)
            if transaction_date < (today - max_age):
                result.add_warning(
                    error_code="TRANSACTION_DATE_TOO_OLD",
                    message=f"Transaction date is older than {self.max_transaction_age_days} days",
                    field_name="transaction_date",
                    details={
                        "transaction_date": str(transaction_date),
                        "max_age_days": self.max_transaction_age_days,
                    },
                )

            # Check if date is too far in the future
            max_future = timedelta(days=self.max_future_days)
            if transaction_date > (today + max_future):
                result.add_error(
                    error_code="TRANSACTION_DATE_TOO_FUTURE",
                    message=f"Transaction date cannot be more than {self.max_future_days} days in the future",
                    field_name="transaction_date",
                    details={
                        "transaction_date": str(transaction_date),
                        "max_future_days": self.max_future_days,
                    },
                )

        except (ValueError, TypeError) as e:
            result.add_error(
                error_code="TRANSACTION_DATE_INVALID_FORMAT",
                message=f"Transaction date has invalid format: {str(e)}",
                field_name="transaction_date",
            )

    def _validate_status(
        self, transaction: ExternalTransaction, result: ValidationResult
    ) -> None:
        """Validate transaction status"""
        if not transaction.status:
            result.add_error(
                error_code="STATUS_MISSING",
                message="Transaction status is required",
                field_name="status",
            )
            return

        if transaction.status.lower() not in self.valid_statuses:
            result.add_error(
                error_code="STATUS_INVALID",
                message=f"Invalid transaction status: {transaction.status}",
                field_name="status",
                details={
                    "status": transaction.status,
                    "valid_statuses": list(self.valid_statuses),
                },
            )

    def _validate_metadata_structure(
        self, transaction: ExternalTransaction, result: ValidationResult
    ) -> None:
        """Validate metadata JSON structure"""
        if transaction.metadata is not None:
            try:
                if isinstance(transaction.metadata, str):
                    json.loads(transaction.metadata)
                elif isinstance(transaction.metadata, dict):
                    # Already a dict, validate it can be serialized
                    json.dumps(transaction.metadata)
                else:
                    result.add_error(
                        error_code="METADATA_INVALID_TYPE",
                        message="Metadata must be a JSON object or valid JSON string",
                        field_name="metadata",
                    )
            except (json.JSONDecodeError, TypeError) as e:
                result.add_error(
                    error_code="METADATA_INVALID_JSON",
                    message=f"Metadata contains invalid JSON: {str(e)}",
                    field_name="metadata",
                )

    def _validate_reference_number(
        self, transaction: ExternalTransaction, result: ValidationResult
    ) -> None:
        """Validate reference number format if present"""
        if transaction.reference_number is not None:
            if len(transaction.reference_number) > 100:
                result.add_error(
                    error_code="REFERENCE_NUMBER_TOO_LONG",
                    message="Reference number exceeds maximum length of 100 characters",
                    field_name="reference_number",
                    details={"length": len(transaction.reference_number)},
                )

    # Business validation helper methods
    def _validate_transaction_processing_state(
        self, transaction: ExternalTransaction, result: ValidationResult
    ) -> None:
        """Validate transaction processing state"""
        if transaction.status != "completed":
            result.add_error(
                error_code="TRANSACTION_NOT_COMPLETED",
                message=f"Transaction status is '{transaction.status}', only 'completed' transactions can be processed",
                field_name="status",
                error_type=ValidationErrorType.BUSINESS,
            )

        if transaction.processed:
            result.add_error(
                error_code="TRANSACTION_ALREADY_PROCESSED",
                message="Transaction has already been processed for invoicing",
                error_type=ValidationErrorType.BUSINESS,
                details={
                    "processing_date": str(transaction.processing_date)
                    if transaction.processing_date
                    else None
                },
            )

    def _validate_transaction_date_range(
        self, transaction: ExternalTransaction, result: ValidationResult
    ) -> None:
        """Validate transaction date is within acceptable business range"""
        if not transaction.transaction_date:
            return  # Already validated in structural validation

        today = date.today()
        transaction_date = transaction.transaction_date

        # Business rule: transactions older than 1 year may have billing issues
        if transaction_date < (today - timedelta(days=365)):
            result.add_warning(
                error_code="TRANSACTION_DATE_VERY_OLD",
                message="Transaction is older than 1 year, may have billing complications",
                field_name="transaction_date",
                error_type=ValidationErrorType.BUSINESS,
                details={"transaction_date": str(transaction_date)},
            )

    def _validate_client_policy_requirements(
        self,
        transaction: ExternalTransaction,
        client_policy: ClientPolicy,
        result: ValidationResult,
    ) -> None:
        """Validate transaction meets client policy requirements"""
        if not client_policy.active:
            result.add_error(
                error_code="CLIENT_POLICY_INACTIVE",
                message=f"Client policy for {transaction.client_id} is not active",
                error_type=ValidationErrorType.BUSINESS,
                details={
                    "client_id": transaction.client_id,
                    "policy_version": client_policy.version,
                },
            )

        # Check currency requirements from policy factors
        policy_factors = client_policy.get_current_factors()
        if "currency_requirements" in policy_factors:
            required_currencies = policy_factors["currency_requirements"]
            if (
                isinstance(required_currencies, list)
                and transaction.currency not in required_currencies
            ):
                result.add_error(
                    error_code="CURRENCY_NOT_ALLOWED_BY_POLICY",
                    message=f"Currency {transaction.currency} is not allowed by client policy",
                    field_name="currency",
                    error_type=ValidationErrorType.BUSINESS,
                    details={"allowed_currencies": required_currencies},
                )

    def _validate_interpreted_rules(
        self,
        transaction: ExternalTransaction,
        client_policy: ClientPolicy,
        result: ValidationResult,
    ) -> None:
        """Validate client has validated interpreted rules"""
        if not client_policy.has_valid_interpreted_rules():
            result.add_error(
                error_code="NO_VALIDATED_INTERPRETED_RULES",
                message=f"Client {transaction.client_id} has no validated interpreted rules",
                error_type=ValidationErrorType.BUSINESS,
                details={
                    "client_id": transaction.client_id,
                    "policy_version": client_policy.version,
                },
            )

    async def _validate_interpreted_rules_async(
        self,
        transaction: ExternalTransaction,
        client_policy: ClientPolicy,
        result: ValidationResult,
    ) -> None:
        """Async version of interpreted rules validation"""
        interpreted_rule = await self._get_interpreted_rule_async(transaction.client_id)

        if interpreted_rule is None:
            result.add_error(
                error_code="NO_INTERPRETED_RULES",
                message=f"No interpreted rules found for client {transaction.client_id}",
                error_type=ValidationErrorType.BUSINESS,
                details={"client_id": transaction.client_id},
            )
        elif not interpreted_rule.is_validated():
            result.add_error(
                error_code="INTERPRETED_RULES_NOT_VALIDATED",
                message=f"Interpreted rules for client {transaction.client_id} are not validated",
                error_type=ValidationErrorType.BUSINESS,
                details={
                    "client_id": transaction.client_id,
                    "validation_status": interpreted_rule.validation_status,
                    "confidence_score": float(interpreted_rule.confidence_score)
                    if interpreted_rule.confidence_score
                    else None,
                },
            )

    def _validate_amount_bounds(
        self,
        transaction: ExternalTransaction,
        client_policy: Optional[ClientPolicy],
        result: ValidationResult,
    ) -> None:
        """Validate amount is within reasonable bounds"""
        if transaction.amount is None:
            return  # Already validated in structural validation

        amount = Decimal(str(transaction.amount))

        if amount < self.min_amount:
            result.add_warning(
                error_code="AMOUNT_BELOW_MINIMUM",
                message=f"Transaction amount {amount} is below minimum threshold {self.min_amount}",
                field_name="amount",
                error_type=ValidationErrorType.BUSINESS,
                details={"amount": str(amount), "minimum": str(self.min_amount)},
            )

        if amount > self.max_amount:
            result.add_warning(
                error_code="AMOUNT_ABOVE_MAXIMUM",
                message=f"Transaction amount {amount} exceeds maximum threshold {self.max_amount}",
                field_name="amount",
                error_type=ValidationErrorType.BUSINESS,
                details={"amount": str(amount), "maximum": str(self.max_amount)},
            )

        # Check client-specific amount limits if available
        if client_policy:
            policy_factors = client_policy.get_current_factors()
            if "amount_limits" in policy_factors:
                limits = policy_factors["amount_limits"]
                if "max_transaction_amount" in limits:
                    max_limit = Decimal(str(limits["max_transaction_amount"]))
                    if amount > max_limit:
                        result.add_error(
                            error_code="AMOUNT_EXCEEDS_CLIENT_LIMIT",
                            message=f"Transaction amount {amount} exceeds client limit {max_limit}",
                            field_name="amount",
                            error_type=ValidationErrorType.BUSINESS,
                            details={
                                "amount": str(amount),
                                "client_limit": str(max_limit),
                            },
                        )

    def _validate_duplicate_processing(
        self, transaction: ExternalTransaction, result: ValidationResult
    ) -> None:
        """Check for duplicate processing (synchronous version)"""
        if transaction.transaction_id in self._processed_transaction_cache:
            result.add_error(
                error_code="DUPLICATE_TRANSACTION_ID",
                message=f"Transaction ID {transaction.transaction_id} has already been processed",
                error_type=ValidationErrorType.BUSINESS,
                details={"transaction_id": transaction.transaction_id},
            )

    async def _validate_duplicate_processing_async(
        self, transaction: ExternalTransaction, result: ValidationResult
    ) -> None:
        """Check for duplicate processing (async version with database check)"""
        try:
            async with get_async_external_session() as session:
                # Check if transaction ID already exists in processed transactions
                existing = await session.execute(
                    "SELECT transaction_id FROM rulepolicyexecutions WHERE transaction_id = :tid AND processed = true",
                    {"tid": transaction.transaction_id},
                )
                if existing.first():
                    result.add_error(
                        error_code="DUPLICATE_TRANSACTION_ID_DB",
                        message=f"Transaction ID {transaction.transaction_id} already exists in processed transactions",
                        error_type=ValidationErrorType.BUSINESS,
                        details={"transaction_id": transaction.transaction_id},
                    )
        except Exception as e:
            logger.warning(
                f"Could not check for duplicate transaction {transaction.transaction_id}: {e}"
            )
            # Don't fail validation due to database check failure

    # Data access helper methods
    def _get_client_policy(self, client_id: str) -> Optional[ClientPolicy]:
        """Get client policy with caching"""
        if client_id in self._client_policy_cache:
            return self._client_policy_cache[client_id]

        try:
            policy = self.client_policy_repo.get_active_policy_for_client(client_id)
            self._client_policy_cache[client_id] = policy
            return policy
        except Exception as e:
            logger.error(f"Error retrieving client policy for {client_id}: {e}")
            return None

    async def _get_client_policy_async(self, client_id: str) -> Optional[ClientPolicy]:
        """Get client policy asynchronously with caching"""
        if client_id in self._client_policy_cache:
            return self._client_policy_cache[client_id]

        try:
            # Use async database session
            async with get_async_local_session() as session:
                result = await session.execute(
                    "SELECT * FROM client_policies WHERE client_id = :client_id AND active = true",
                    {"client_id": client_id},
                )
                row = result.first()
                if row:
                    # Convert row to ClientPolicy object (simplified)
                    policy = ClientPolicy(
                        id=row.id,
                        client_id=row.client_id,
                        policy_text=row.policy_text,
                        factors_json=row.factors_json,
                        version=row.version,
                        active=row.active,
                    )
                    self._client_policy_cache[client_id] = policy
                    return policy
                else:
                    self._client_policy_cache[client_id] = None
                    return None
        except Exception as e:
            logger.error(f"Error retrieving client policy async for {client_id}: {e}")
            return None

    async def _get_interpreted_rule_async(
        self, client_id: str
    ) -> Optional[InterpretedRule]:
        """Get interpreted rule asynchronously with caching"""
        if client_id in self._interpreted_rule_cache:
            return self._interpreted_rule_cache[client_id]

        try:
            # Use async database session
            async with get_async_local_session() as session:
                result = await session.execute(
                    """SELECT * FROM interpreted_rules 
                       WHERE client_id = :client_id AND validation_status = 'validated'
                       ORDER BY policy_version DESC, last_interpreted DESC
                       LIMIT 1""",
                    {"client_id": client_id},
                )
                row = result.first()
                if row:
                    # Convert row to InterpretedRule object (simplified)
                    rule = InterpretedRule(
                        id=row.id,
                        client_id=row.client_id,
                        policy_version=row.policy_version,
                        parsed_rules=row.parsed_rules,
                        confidence_score=row.confidence_score,
                        validation_status=row.validation_status,
                    )
                    self._interpreted_rule_cache[client_id] = rule
                    return rule
                else:
                    self._interpreted_rule_cache[client_id] = None
                    return None
        except Exception as e:
            logger.error(
                f"Error retrieving interpreted rule async for {client_id}: {e}"
            )
            return None

    async def _preload_validation_data_async(self, client_ids: List[str]) -> None:
        """Preload client policies and interpreted rules for batch validation"""
        try:
            # Preload client policies
            async with get_async_local_session() as session:
                # Load all active policies for the client IDs
                result = await session.execute(
                    "SELECT * FROM client_policies WHERE client_id = ANY(:client_ids) AND active = true",
                    {"client_ids": client_ids},
                )
                for row in result:
                    policy = ClientPolicy(
                        id=row.id,
                        client_id=row.client_id,
                        policy_text=row.policy_text,
                        factors_json=row.factors_json,
                        version=row.version,
                        active=row.active,
                    )
                    self._client_policy_cache[row.client_id] = policy

                # Load all validated interpreted rules for the client IDs
                result = await session.execute(
                    """SELECT DISTINCT ON (client_id) * FROM interpreted_rules 
                       WHERE client_id = ANY(:client_ids) AND validation_status = 'validated'
                       ORDER BY client_id, policy_version DESC, last_interpreted DESC""",
                    {"client_ids": client_ids},
                )
                for row in result:
                    rule = InterpretedRule(
                        id=row.id,
                        client_id=row.client_id,
                        policy_version=row.policy_version,
                        parsed_rules=row.parsed_rules,
                        confidence_score=row.confidence_score,
                        validation_status=row.validation_status,
                    )
                    self._interpreted_rule_cache[row.client_id] = rule

                # Mark clients without policies/rules as None in cache
                for client_id in client_ids:
                    if client_id not in self._client_policy_cache:
                        self._client_policy_cache[client_id] = None
                    if client_id not in self._interpreted_rule_cache:
                        self._interpreted_rule_cache[client_id] = None

        except Exception as e:
            logger.error(f"Error preloading validation data: {e}")

    async def _validate_batch_against_processed_async(
        self,
        transactions: List[ExternalTransaction],
        batch_result: BatchValidationResult,
    ) -> None:
        """Cross-reference batch transactions with existing processed transactions"""
        try:
            transaction_ids = [t.transaction_id for t in transactions]

            async with get_async_external_session() as session:
                result = await session.execute(
                    "SELECT transaction_id FROM rulepolicyexecutions WHERE transaction_id = ANY(:ids) AND processed = true",
                    {"ids": transaction_ids},
                )
                processed_ids = {row.transaction_id for row in result}

                # Update validation results for already processed transactions
                for validation_result in batch_result.validation_results:
                    if validation_result.transaction_id in processed_ids:
                        validation_result.add_error(
                            error_code="TRANSACTION_ALREADY_PROCESSED_DB",
                            message=f"Transaction {validation_result.transaction_id} is already processed in database",
                            error_type=ValidationErrorType.BUSINESS,
                        )
                        if validation_result.is_valid:
                            batch_result.valid_transactions -= 1
                            batch_result.invalid_transactions += 1

        except Exception as e:
            logger.warning(
                f"Could not cross-reference batch with processed transactions: {e}"
            )

    def clear_cache(self) -> None:
        """Clear validation cache"""
        self._client_policy_cache.clear()
        self._interpreted_rule_cache.clear()
        self._processed_transaction_cache.clear()
        logger.info("Validation cache cleared")

    def get_cache_stats(self) -> Dict[str, int]:
        """Get cache statistics"""
        return {
            "client_policy_cache_size": len(self._client_policy_cache),
            "interpreted_rule_cache_size": len(self._interpreted_rule_cache),
            "processed_transaction_cache_size": len(self._processed_transaction_cache),
        }


# Global validator instance
transaction_validator = TransactionValidator()


# Utility functions
def validate_transaction(transaction: ExternalTransaction) -> ValidationResult:
    """Convenience function to validate a single transaction"""
    structural_result = transaction_validator.validate_transaction_structure(
        transaction
    )
    if not structural_result.is_valid:
        return structural_result

    business_result = transaction_validator.validate_business_rules(transaction)

    # Combine results
    combined_result = ValidationResult(
        is_valid=structural_result.is_valid and business_result.is_valid,
        transaction_id=transaction.transaction_id,
    )
    combined_result.errors.extend(structural_result.errors)
    combined_result.errors.extend(business_result.errors)
    combined_result.warnings.extend(structural_result.warnings)
    combined_result.warnings.extend(business_result.warnings)

    return combined_result


async def validate_transactions_async(
    transactions: List[ExternalTransaction],
) -> BatchValidationResult:
    """Convenience function to validate multiple transactions asynchronously"""
    return await transaction_validator.validate_transaction_batch_async(transactions)


# Export all classes and functions
__all__ = [
    "TransactionValidator",
    "ValidationResult",
    "BatchValidationResult",
    "ValidationError",
    "ValidationErrorType",
    "ValidationSeverity",
    "transaction_validator",
    "validate_transaction",
    "validate_transactions_async",
]
