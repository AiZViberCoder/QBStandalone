"""
Pydantic models and type definitions for transaction processing services.

This module defines all the data models, enums, and type definitions used
throughout the transaction processing system, including validation results,
processing results, invoice calculations, batch processing, and error handling.
"""

from datetime import date, datetime
from enum import Enum
from typing import (
    Any,
    AsyncGenerator,
    Awaitable,
    Callable,
    Dict,
    List,
    Optional,
    Protocol,
    Union,
    runtime_checkable,
)

from pydantic import BaseModel, Field, validator
from pydantic.types import NonNegativeFloat, NonNegativeInt, PositiveFloat, PositiveInt

# =============================================================================
# ENUMS AND STATUS DEFINITIONS
# =============================================================================


class ProcessingStatus(str, Enum):
    """Enumeration for transaction processing status values."""

    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"
    SKIPPED = "skipped"


class ValidationSeverity(str, Enum):
    """Enumeration for validation error severity levels."""

    ERROR = "error"
    WARNING = "warning"
    INFO = "info"


class ErrorCategory(str, Enum):
    """Enumeration for error categorization."""

    STRUCTURAL = "structural"
    BUSINESS = "business"
    SYSTEM = "system"
    CALCULATION = "calculation"
    EXTERNAL = "external"


class RuleType(str, Enum):
    """Enumeration for billing rule types."""

    FIXED_CHARGE = "fixed_charge"
    PER_TRANSACTION = "per_transaction"
    PERCENTAGE_DISCOUNT = "percentage_discount"
    TIERED_PRICING = "tiered_pricing"
    METADATA_BASED = "metadata_based"
    VOLUME_DISCOUNT = "volume_discount"


class BatchStatus(str, Enum):
    """Enumeration for batch processing status."""

    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"
    PAUSED = "paused"


# =============================================================================
# VALIDATION RESULT MODELS
# =============================================================================


class ValidationError(BaseModel):
    """Model for individual validation errors."""

    error_code: str = Field(
        ..., description="Unique error code for programmatic handling"
    )
    field_name: Optional[str] = Field(
        None, description="Field name that caused the error"
    )
    message: str = Field(..., description="Human-readable error message")
    severity: ValidationSeverity = Field(
        ValidationSeverity.ERROR, description="Error severity level"
    )
    context: Optional[Dict[str, Any]] = Field(
        None, description="Additional context for the error"
    )

    class Config:
        use_enum_values = True
        schema_extra = {
            "example": {
                "error_code": "INVALID_AMOUNT",
                "field_name": "amount",
                "message": "Transaction amount must be positive",
                "severity": "error",
                "context": {"provided_value": -10.50},
            }
        }


class ValidationResult(BaseModel):
    """Model for transaction validation results."""

    is_valid: bool = Field(..., description="Whether the transaction passed validation")
    transaction_id: str = Field(..., description="ID of the validated transaction")
    errors: List[ValidationError] = Field(
        default_factory=list, description="List of validation errors"
    )
    warnings: List[ValidationError] = Field(
        default_factory=list, description="List of validation warnings"
    )
    validation_timestamp: datetime = Field(
        default_factory=datetime.utcnow, description="When validation occurred"
    )
    validation_duration_ms: Optional[float] = Field(
        None, description="Validation duration in milliseconds"
    )

    @property
    def has_errors(self) -> bool:
        """Check if there are any errors."""
        return len(self.errors) > 0

    @property
    def has_warnings(self) -> bool:
        """Check if there are any warnings."""
        return len(self.warnings) > 0

    @property
    def error_count(self) -> int:
        """Get total number of errors."""
        return len(self.errors)

    @property
    def warning_count(self) -> int:
        """Get total number of warnings."""
        return len(self.warnings)

    def get_errors_by_category(self, category: ErrorCategory) -> List[ValidationError]:
        """Get errors filtered by category."""
        return [
            error
            for error in self.errors
            if error.context and error.context.get("category") == category
        ]

    class Config:
        use_enum_values = True
        schema_extra = {
            "example": {
                "is_valid": False,
                "transaction_id": "TXN-123456",
                "errors": [
                    {
                        "error_code": "INVALID_CURRENCY",
                        "field_name": "currency",
                        "message": "Currency code must be 3 characters",
                        "severity": "error",
                    }
                ],
                "warnings": [],
                "validation_timestamp": "2023-12-01T10:30:00Z",
                "validation_duration_ms": 15.5,
            }
        }


class BatchValidationResult(BaseModel):
    """Model for batch validation results."""

    batch_id: str = Field(..., description="Unique identifier for the validation batch")
    total_transactions: PositiveInt = Field(
        ..., description="Total number of transactions validated"
    )
    valid_transactions: NonNegativeInt = Field(
        ..., description="Number of valid transactions"
    )
    invalid_transactions: NonNegativeInt = Field(
        ..., description="Number of invalid transactions"
    )
    validation_results: List[ValidationResult] = Field(
        ..., description="Individual validation results"
    )
    batch_validation_timestamp: datetime = Field(
        default_factory=datetime.utcnow, description="When batch validation started"
    )
    batch_validation_duration_ms: Optional[float] = Field(
        None, description="Total batch validation duration"
    )

    @validator("invalid_transactions")
    def validate_transaction_counts(cls, v, values):
        """Validate that transaction counts add up correctly."""
        if "valid_transactions" in values and "total_transactions" in values:
            if v + values["valid_transactions"] != values["total_transactions"]:
                raise ValueError(
                    "Valid + invalid transactions must equal total transactions"
                )
        return v

    @property
    def success_rate(self) -> float:
        """Calculate validation success rate as percentage."""
        if self.total_transactions == 0:
            return 0.0
        return (self.valid_transactions / self.total_transactions) * 100

    @property
    def failure_rate(self) -> float:
        """Calculate validation failure rate as percentage."""
        return 100.0 - self.success_rate

    def get_failed_transaction_ids(self) -> List[str]:
        """Get list of transaction IDs that failed validation."""
        return [
            result.transaction_id
            for result in self.validation_results
            if not result.is_valid
        ]

    class Config:
        use_enum_values = True


# =============================================================================
# PROCESSING RESULT MODELS
# =============================================================================


class ProcessingError(BaseModel):
    """Model for processing errors."""

    error_code: str = Field(..., description="Unique error code")
    error_category: ErrorCategory = Field(..., description="Error category")
    message: str = Field(..., description="Error message")
    details: Optional[Dict[str, Any]] = Field(
        None, description="Additional error details"
    )
    timestamp: datetime = Field(
        default_factory=datetime.utcnow, description="When error occurred"
    )
    retry_possible: bool = Field(True, description="Whether this error can be retried")

    class Config:
        use_enum_values = True


class ProcessingResult(BaseModel):
    """Model for individual transaction processing results."""

    success: bool = Field(..., description="Whether processing was successful")
    transaction_id: str = Field(..., description="ID of the processed transaction")
    invoice_preview_id: Optional[str] = Field(
        None, description="Generated invoice preview ID"
    )
    processing_status: ProcessingStatus = Field(
        ..., description="Final processing status"
    )
    processing_timestamp: datetime = Field(
        default_factory=datetime.utcnow, description="When processing occurred"
    )
    processing_duration_ms: Optional[float] = Field(
        None, description="Processing duration in milliseconds"
    )
    errors: List[ProcessingError] = Field(
        default_factory=list, description="Processing errors"
    )
    warnings: List[ProcessingError] = Field(
        default_factory=list, description="Processing warnings"
    )
    metadata: Optional[Dict[str, Any]] = Field(
        None, description="Additional processing metadata"
    )

    @property
    def has_errors(self) -> bool:
        """Check if there are any errors."""
        return len(self.errors) > 0

    @property
    def has_warnings(self) -> bool:
        """Check if there are any warnings."""
        return len(self.warnings) > 0

    @property
    def is_retryable(self) -> bool:
        """Check if processing can be retried based on error types."""
        if not self.has_errors:
            return False
        return any(error.retry_possible for error in self.errors)

    class Config:
        use_enum_values = True


class BatchProcessingResult(BaseModel):
    """Model for batch processing results."""

    batch_id: str = Field(..., description="Unique identifier for the processing batch")
    total_processed: NonNegativeInt = Field(
        ..., description="Total number of transactions processed"
    )
    success_count: NonNegativeInt = Field(
        ..., description="Number of successfully processed transactions"
    )
    failure_count: NonNegativeInt = Field(
        ..., description="Number of failed transactions"
    )
    skipped_count: NonNegativeInt = Field(
        0, description="Number of skipped transactions"
    )
    processing_results: List[ProcessingResult] = Field(
        ..., description="Individual processing results"
    )
    batch_status: BatchStatus = Field(..., description="Overall batch status")
    batch_start_time: datetime = Field(..., description="When batch processing started")
    batch_end_time: Optional[datetime] = Field(
        None, description="When batch processing ended"
    )
    batch_duration_ms: Optional[float] = Field(
        None, description="Total batch processing duration"
    )
    errors: List[ProcessingError] = Field(
        default_factory=list, description="Batch-level errors"
    )

    @validator("failure_count", "skipped_count")
    def validate_counts(cls, v, values):
        """Validate that counts add up correctly."""
        if "success_count" in values and "total_processed" in values:
            success = values["success_count"]
            total = values["total_processed"]
            if "failure_count" in values:
                failure = values.get("failure_count", 0)
                skipped = (
                    v
                    if cls.__name__ == "skipped_count"
                    else values.get("skipped_count", 0)
                )
                if success + failure + skipped != total:
                    raise ValueError(
                        "Success + failure + skipped must equal total processed"
                    )
        return v

    @property
    def success_rate(self) -> float:
        """Calculate processing success rate as percentage."""
        if self.total_processed == 0:
            return 0.0
        return (self.success_count / self.total_processed) * 100

    @property
    def failure_rate(self) -> float:
        """Calculate processing failure rate as percentage."""
        if self.total_processed == 0:
            return 0.0
        return (self.failure_count / self.total_processed) * 100

    @property
    def is_completed(self) -> bool:
        """Check if batch processing is completed."""
        return self.batch_status in [
            BatchStatus.COMPLETED,
            BatchStatus.FAILED,
            BatchStatus.CANCELLED,
        ]

    def get_failed_transaction_ids(self) -> List[str]:
        """Get list of transaction IDs that failed processing."""
        return [
            result.transaction_id
            for result in self.processing_results
            if not result.success
        ]

    def get_retryable_transaction_ids(self) -> List[str]:
        """Get list of transaction IDs that can be retried."""
        return [
            result.transaction_id
            for result in self.processing_results
            if not result.success and result.is_retryable
        ]

    class Config:
        use_enum_values = True


# =============================================================================
# INVOICE CALCULATION MODELS
# =============================================================================


class LineItem(BaseModel):
    """Model for invoice line items."""

    description: str = Field(..., description="Description of the line item")
    quantity: PositiveFloat = Field(..., description="Quantity of the item")
    rate: NonNegativeFloat = Field(..., description="Rate per unit")
    amount: NonNegativeFloat = Field(
        ..., description="Total amount for this line (quantity * rate)"
    )
    item_code: Optional[str] = Field(None, description="Item code or SKU")
    tax_code: Optional[str] = Field(None, description="Tax code for this line item")
    metadata: Optional[Dict[str, Any]] = Field(
        None, description="Additional line item metadata"
    )

    @validator("amount")
    def validate_amount(cls, v, values):
        """Validate that amount equals quantity * rate."""
        if "quantity" in values and "rate" in values:
            expected_amount = values["quantity"] * values["rate"]
            if abs(v - expected_amount) > 0.01:  # Allow for small rounding differences
                raise ValueError(
                    f"Amount {v} does not match quantity * rate ({expected_amount})"
                )
        return v

    @property
    def calculated_amount(self) -> float:
        """Calculate amount from quantity and rate."""
        return self.quantity * self.rate

    class Config:
        schema_extra = {
            "example": {
                "description": "API Transaction Processing",
                "quantity": 1000,
                "rate": 0.01,
                "amount": 10.00,
                "item_code": "API_PROC",
                "tax_code": "TAX_EXEMPT",
            }
        }


class AppliedRule(BaseModel):
    """Model for tracking applied billing rules."""

    rule_id: int = Field(..., description="ID of the applied rule")
    rule_type: RuleType = Field(..., description="Type of the applied rule")
    rule_name: str = Field(..., description="Name of the applied rule")
    rule_description: Optional[str] = Field(
        None, description="Description of the applied rule"
    )
    applied_amount: NonNegativeFloat = Field(
        ..., description="Amount calculated by this rule"
    )
    rule_parameters: Dict[str, Any] = Field(
        ..., description="Parameters used for rule calculation"
    )
    calculation_details: Optional[Dict[str, Any]] = Field(
        None, description="Detailed calculation breakdown"
    )

    class Config:
        use_enum_values = True
        schema_extra = {
            "example": {
                "rule_id": 123,
                "rule_type": "per_transaction",
                "rule_name": "API Transaction Fee",
                "applied_amount": 10.00,
                "rule_parameters": {"rate": 0.01, "minimum": 5.00},
                "calculation_details": {
                    "transaction_count": 1000,
                    "base_amount": 10.00,
                },
            }
        }


class InvoiceCalculationResult(BaseModel):
    """Model for invoice calculation results."""

    line_items: List[LineItem] = Field(..., description="Calculated line items")
    applied_rules: List[AppliedRule] = Field(..., description="Rules that were applied")
    subtotal: NonNegativeFloat = Field(
        ..., description="Subtotal before discounts and taxes"
    )
    discount_amount: NonNegativeFloat = Field(
        0.0, description="Total discount amount applied"
    )
    tax_amount: NonNegativeFloat = Field(0.0, description="Total tax amount")
    total_amount: NonNegativeFloat = Field(..., description="Final total amount")
    currency: str = Field("USD", description="Currency code")
    calculation_timestamp: datetime = Field(
        default_factory=datetime.utcnow, description="When calculation occurred"
    )
    calculation_duration_ms: Optional[float] = Field(
        None, description="Calculation duration in milliseconds"
    )
    calculation_details: Optional[Dict[str, Any]] = Field(
        None, description="Detailed calculation breakdown"
    )
    policy_snapshot: Optional[Dict[str, Any]] = Field(
        None, description="Snapshot of applied policy and rules"
    )

    @validator("currency")
    def validate_currency(cls, v):
        """Validate currency code format."""
        if len(v) != 3:
            raise ValueError("Currency code must be exactly 3 characters")
        return v.upper()

    @validator("total_amount")
    def validate_total_amount(cls, v, values):
        """Validate that total amount is calculated correctly."""
        if (
            "subtotal" in values
            and "discount_amount" in values
            and "tax_amount" in values
        ):
            expected_total = (
                values["subtotal"] - values["discount_amount"] + values["tax_amount"]
            )
            if abs(v - expected_total) > 0.01:  # Allow for small rounding differences
                raise ValueError(
                    f"Total amount {v} does not match calculated total ({expected_total})"
                )
        return v

    @property
    def line_item_count(self) -> int:
        """Get number of line items."""
        return len(self.line_items)

    @property
    def rule_count(self) -> int:
        """Get number of applied rules."""
        return len(self.applied_rules)

    @property
    def effective_rate(self) -> float:
        """Calculate effective rate as percentage of subtotal."""
        if self.subtotal == 0:
            return 0.0
        return (self.total_amount / self.subtotal) * 100

    def get_rules_by_type(self, rule_type: RuleType) -> List[AppliedRule]:
        """Get applied rules filtered by type."""
        return [rule for rule in self.applied_rules if rule.rule_type == rule_type]

    class Config:
        use_enum_values = True


# =============================================================================
# BATCH PROCESSING MODELS
# =============================================================================


class BatchConfiguration(BaseModel):
    """Model for batch processing configuration."""

    batch_size: PositiveInt = Field(
        100, description="Number of transactions to process in each batch"
    )
    max_workers: PositiveInt = Field(
        4, description="Maximum number of concurrent workers"
    )
    timeout_seconds: PositiveInt = Field(
        300, description="Timeout for batch processing in seconds"
    )
    retry_attempts: NonNegativeInt = Field(
        3, description="Maximum number of retry attempts for failed transactions"
    )
    retry_delay_seconds: NonNegativeInt = Field(
        60, description="Delay between retry attempts in seconds"
    )
    enable_parallel_processing: bool = Field(
        True, description="Whether to enable parallel processing"
    )
    memory_limit_mb: Optional[PositiveInt] = Field(
        None, description="Memory limit for batch processing in MB"
    )

    @validator("batch_size")
    def validate_batch_size(cls, v):
        """Validate batch size is reasonable."""
        if v > 10000:
            raise ValueError("Batch size cannot exceed 10,000 transactions")
        return v

    @validator("max_workers")
    def validate_max_workers(cls, v):
        """Validate max workers is reasonable."""
        if v > 50:
            raise ValueError("Max workers cannot exceed 50")
        return v

    class Config:
        schema_extra = {
            "example": {
                "batch_size": 500,
                "max_workers": 8,
                "timeout_seconds": 600,
                "retry_attempts": 3,
                "retry_delay_seconds": 120,
                "enable_parallel_processing": True,
            }
        }


class BatchProgress(BaseModel):
    """Model for tracking batch processing progress."""

    batch_id: str = Field(..., description="Unique identifier for the batch")
    total_transactions: NonNegativeInt = Field(
        ..., description="Total number of transactions in the batch"
    )
    processed_count: NonNegativeInt = Field(
        0, description="Number of transactions processed so far"
    )
    success_count: NonNegativeInt = Field(
        0, description="Number of successfully processed transactions"
    )
    failure_count: NonNegativeInt = Field(
        0, description="Number of failed transactions"
    )
    skipped_count: NonNegativeInt = Field(
        0, description="Number of skipped transactions"
    )
    current_status: BatchStatus = Field(
        BatchStatus.PENDING, description="Current batch status"
    )
    start_time: Optional[datetime] = Field(
        None, description="When batch processing started"
    )
    estimated_completion_time: Optional[datetime] = Field(
        None, description="Estimated completion time"
    )
    current_transaction_id: Optional[str] = Field(
        None, description="Currently processing transaction ID"
    )
    error_message: Optional[str] = Field(
        None, description="Error message if batch failed"
    )

    @property
    def progress_percentage(self) -> float:
        """Calculate progress as percentage."""
        if self.total_transactions == 0:
            return 0.0
        return (self.processed_count / self.total_transactions) * 100

    @property
    def is_running(self) -> bool:
        """Check if batch is currently running."""
        return self.current_status == BatchStatus.RUNNING

    @property
    def is_completed(self) -> bool:
        """Check if batch is completed."""
        return self.current_status in [
            BatchStatus.COMPLETED,
            BatchStatus.FAILED,
            BatchStatus.CANCELLED,
        ]

    @property
    def remaining_transactions(self) -> int:
        """Get number of remaining transactions."""
        return max(0, self.total_transactions - self.processed_count)

    class Config:
        use_enum_values = True


class BatchStatistics(BaseModel):
    """Model for batch processing performance statistics."""

    batch_id: str = Field(..., description="Unique identifier for the batch")
    total_duration_ms: Optional[float] = Field(
        None, description="Total processing duration in milliseconds"
    )
    average_transaction_duration_ms: Optional[float] = Field(
        None, description="Average time per transaction"
    )
    transactions_per_second: Optional[float] = Field(
        None, description="Processing throughput"
    )
    memory_usage_mb: Optional[float] = Field(
        None, description="Peak memory usage in MB"
    )
    cpu_usage_percentage: Optional[float] = Field(
        None, description="Average CPU usage percentage"
    )
    database_query_count: Optional[int] = Field(
        None, description="Total number of database queries"
    )
    database_query_duration_ms: Optional[float] = Field(
        None, description="Total database query time"
    )
    cache_hit_rate: Optional[float] = Field(
        None, description="Cache hit rate as percentage"
    )
    error_rate: Optional[float] = Field(None, description="Error rate as percentage")
    retry_rate: Optional[float] = Field(None, description="Retry rate as percentage")

    @property
    def efficiency_score(self) -> Optional[float]:
        """Calculate efficiency score based on various metrics."""
        if not all(
            [self.transactions_per_second, self.error_rate, self.cache_hit_rate]
        ):
            return None

        # Simple efficiency calculation (can be enhanced)
        throughput_score = min(
            self.transactions_per_second / 10, 100
        )  # Normalize to 100
        error_penalty = self.error_rate * 2  # Penalize errors
        cache_bonus = self.cache_hit_rate / 2  # Bonus for cache hits

        return max(0, throughput_score - error_penalty + cache_bonus)

    class Config:
        schema_extra = {
            "example": {
                "batch_id": "batch_123",
                "total_duration_ms": 45000,
                "average_transaction_duration_ms": 45,
                "transactions_per_second": 22.2,
                "memory_usage_mb": 256,
                "cpu_usage_percentage": 65.5,
                "error_rate": 2.5,
                "cache_hit_rate": 85.0,
            }
        }


# =============================================================================
# ERROR AND EXCEPTION MODELS
# =============================================================================


class TransactionProcessingError(Exception):
    """Base exception for transaction processing errors."""

    def __init__(
        self,
        message: str,
        error_code: str = None,
        category: ErrorCategory = ErrorCategory.SYSTEM,
        details: Dict[str, Any] = None,
        retry_possible: bool = True,
    ):
        super().__init__(message)
        self.message = message
        self.error_code = error_code or "PROCESSING_ERROR"
        self.category = category
        self.details = details or {}
        self.retry_possible = retry_possible
        self.timestamp = datetime.utcnow()

    def to_processing_error(self) -> ProcessingError:
        """Convert to ProcessingError model."""
        return ProcessingError(
            error_code=self.error_code,
            error_category=self.category,
            message=self.message,
            details=self.details,
            timestamp=self.timestamp,
            retry_possible=self.retry_possible,
        )


class TransactionValidationError(TransactionProcessingError):
    """Exception for transaction validation errors."""

    def __init__(self, message: str, field_name: str = None, **kwargs):
        super().__init__(message, category=ErrorCategory.STRUCTURAL, **kwargs)
        self.field_name = field_name


class BusinessRuleValidationError(TransactionProcessingError):
    """Exception for business rule validation errors."""

    def __init__(self, message: str, rule_name: str = None, **kwargs):
        super().__init__(message, category=ErrorCategory.BUSINESS, **kwargs)
        self.rule_name = rule_name


class CalculationError(TransactionProcessingError):
    """Exception for invoice calculation errors."""

    def __init__(self, message: str, calculation_step: str = None, **kwargs):
        super().__init__(message, category=ErrorCategory.CALCULATION, **kwargs)
        self.calculation_step = calculation_step


class ExternalDatabaseError(TransactionProcessingError):
    """Exception for external database errors."""

    def __init__(self, message: str, **kwargs):
        super().__init__(
            message, category=ErrorCategory.EXTERNAL, retry_possible=True, **kwargs
        )


class BatchProcessingError(TransactionProcessingError):
    """Exception for batch processing errors."""

    def __init__(self, message: str, batch_id: str = None, **kwargs):
        super().__init__(message, **kwargs)
        self.batch_id = batch_id


# =============================================================================
# PROTOCOL DEFINITIONS AND TYPE HINTS
# =============================================================================


@runtime_checkable
class TransactionReaderProtocol(Protocol):
    """Protocol for transaction reader services."""

    async def get_unprocessed_transactions_async(
        self, client_id: Optional[str] = None, limit: Optional[int] = None
    ) -> List[Any]:
        """Get unprocessed transactions."""
        ...

    async def get_transactions_by_date_range_async(
        self, start_date: date, end_date: date, client_id: Optional[str] = None
    ) -> List[Any]:
        """Get transactions by date range."""
        ...

    def stream_unprocessed_transactions(
        self, batch_size: int = 100, client_id: Optional[str] = None
    ) -> AsyncGenerator[List[Any], None]:
        """Stream unprocessed transactions in batches."""
        ...


@runtime_checkable
class TransactionValidatorProtocol(Protocol):
    """Protocol for transaction validator services."""

    async def validate_transaction_async(self, transaction: Any) -> ValidationResult:
        """Validate a single transaction."""
        ...

    async def validate_transaction_batch_async(
        self, transactions: List[Any]
    ) -> BatchValidationResult:
        """Validate a batch of transactions."""
        ...


@runtime_checkable
class InvoiceCalculationEngineProtocol(Protocol):
    """Protocol for invoice calculation engine services."""

    async def calculate_invoice_for_transactions(
        self, transactions: List[Any], interpreted_rule: Any
    ) -> InvoiceCalculationResult:
        """Calculate invoice for transactions using interpreted rules."""
        ...


@runtime_checkable
class TransactionProcessorProtocol(Protocol):
    """Protocol for transaction processor services."""

    async def process_transactions_batch_async(
        self, client_id: Optional[str] = None, batch_size: Optional[int] = None
    ) -> BatchProcessingResult:
        """Process a batch of transactions."""
        ...


# Type aliases for common types
TransactionList = List[Any]
ValidationResultList = List[ValidationResult]
ProcessingResultList = List[ProcessingResult]
LineItemList = List[LineItem]
AppliedRuleList = List[AppliedRule]

# Async generator types
TransactionAsyncGenerator = AsyncGenerator[List[Any], None]
ValidationAsyncGenerator = AsyncGenerator[ValidationResult, None]
ProcessingAsyncGenerator = AsyncGenerator[ProcessingResult, None]

# Callback types
ValidationCallback = Callable[[ValidationResult], Awaitable[None]]
ProcessingCallback = Callable[[ProcessingResult], Awaitable[None]]
BatchProgressCallback = Callable[[BatchProgress], Awaitable[None]]

# Union types for different scenarios
ProcessingInput = Union[
    str, List[str], Dict[str, Any]
]  # Transaction ID, list of IDs, or filter criteria
ValidationInput = Union[Any, List[Any]]  # Single transaction or list of transactions
CalculationInput = Union[
    List[Any], Dict[str, List[Any]]
]  # Transactions or grouped by client

# Configuration types
BatchConfigDict = Dict[str, Union[int, bool, float]]
ProcessingConfigDict = Dict[str, Any]
ValidationConfigDict = Dict[str, Any]


# =============================================================================
# UTILITY MODELS
# =============================================================================


class DateRange(BaseModel):
    """Model for date range specifications."""

    start_date: date = Field(..., description="Start date (inclusive)")
    end_date: date = Field(..., description="End date (inclusive)")

    @validator("end_date")
    def validate_date_range(cls, v, values):
        """Validate that end date is after start date."""
        if "start_date" in values and v < values["start_date"]:
            raise ValueError("End date must be after start date")
        return v

    @property
    def duration_days(self) -> int:
        """Get duration in days."""
        return (self.end_date - self.start_date).days + 1

    def contains_date(self, check_date: date) -> bool:
        """Check if a date falls within this range."""
        return self.start_date <= check_date <= self.end_date


class ClientFilter(BaseModel):
    """Model for client filtering criteria."""

    client_ids: Optional[List[str]] = Field(
        None, description="Specific client IDs to include"
    )
    exclude_client_ids: Optional[List[str]] = Field(
        None, description="Client IDs to exclude"
    )
    has_active_policy: Optional[bool] = Field(
        None, description="Filter by active policy status"
    )
    has_validated_rules: Optional[bool] = Field(
        None, description="Filter by validated rules status"
    )

    def matches_client(
        self, client_id: str, has_policy: bool = True, has_rules: bool = True
    ) -> bool:
        """Check if a client matches the filter criteria."""
        if self.client_ids and client_id not in self.client_ids:
            return False
        if self.exclude_client_ids and client_id in self.exclude_client_ids:
            return False
        if self.has_active_policy is not None and has_policy != self.has_active_policy:
            return False
        if (
            self.has_validated_rules is not None
            and has_rules != self.has_validated_rules
        ):
            return False
        return True


class ProcessingMetrics(BaseModel):
    """Model for processing performance metrics."""

    timestamp: datetime = Field(
        default_factory=datetime.utcnow, description="Metric timestamp"
    )
    transactions_processed: NonNegativeInt = Field(
        0, description="Number of transactions processed"
    )
    processing_duration_ms: NonNegativeFloat = Field(
        0, description="Processing duration in milliseconds"
    )
    memory_usage_mb: Optional[NonNegativeFloat] = Field(
        None, description="Memory usage in MB"
    )
    cpu_usage_percentage: Optional[NonNegativeFloat] = Field(
        None, description="CPU usage percentage"
    )
    database_connections: Optional[NonNegativeInt] = Field(
        None, description="Number of database connections"
    )
    cache_operations: Optional[NonNegativeInt] = Field(
        None, description="Number of cache operations"
    )

    @property
    def throughput_per_second(self) -> float:
        """Calculate throughput in transactions per second."""
        if self.processing_duration_ms == 0:
            return 0.0
        return (self.transactions_processed * 1000) / self.processing_duration_ms

    @property
    def average_transaction_time_ms(self) -> float:
        """Calculate average time per transaction in milliseconds."""
        if self.transactions_processed == 0:
            return 0.0
        return self.processing_duration_ms / self.transactions_processed


# =============================================================================
# EXPORT ALL MODELS AND TYPES
# =============================================================================

__all__ = [
    # Enums
    "ProcessingStatus",
    "ValidationSeverity",
    "ErrorCategory",
    "RuleType",
    "BatchStatus",
    # Validation Models
    "ValidationError",
    "ValidationResult",
    "BatchValidationResult",
    # Processing Models
    "ProcessingError",
    "ProcessingResult",
    "BatchProcessingResult",
    # Invoice Calculation Models
    "LineItem",
    "AppliedRule",
    "InvoiceCalculationResult",
    # Batch Processing Models
    "BatchConfiguration",
    "BatchProgress",
    "BatchStatistics",
    # Exception Classes
    "TransactionProcessingError",
    "TransactionValidationError",
    "BusinessRuleValidationError",
    "CalculationError",
    "ExternalDatabaseError",
    "BatchProcessingError",
    # Protocols
    "TransactionReaderProtocol",
    "TransactionValidatorProtocol",
    "InvoiceCalculationEngineProtocol",
    "TransactionProcessorProtocol",
    # Type Aliases
    "TransactionList",
    "ValidationResultList",
    "ProcessingResultList",
    "LineItemList",
    "AppliedRuleList",
    "TransactionAsyncGenerator",
    "ValidationAsyncGenerator",
    "ProcessingAsyncGenerator",
    "ValidationCallback",
    "ProcessingCallback",
    "BatchProgressCallback",
    "ProcessingInput",
    "ValidationInput",
    "CalculationInput",
    "BatchConfigDict",
    "ProcessingConfigDict",
    "ValidationConfigDict",
    # Utility Models
    "DateRange",
    "ClientFilter",
    "ProcessingMetrics",
]
