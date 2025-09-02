"""
Transaction processing services package.

This package encapsulates all transaction processing business logic and provides
a clean interface for the application layer. It includes services for reading
transactions from external databases, validating transaction data, calculating
invoices using interpreted billing rules, and orchestrating batch processing
operations.

The package is designed to work with the existing dual database architecture,
reading from external transaction sources and writing processed results to the
local database for invoice generation.
"""

# Import all service classes for external use
# Import invoicing services
from ..invoicing import InvoiceCalculationEngine, InvoicePreviewService
from .batch_service import BatchProcessingService
from .processor import TransactionProcessor
from .reader import TransactionReader
from .types import (
    AppliedRule,
    # Batch processing models
    BatchConfiguration,
    BatchProcessingError,
    BatchProcessingResult,
    BatchProgress,
    BatchStatistics,
    BatchValidationResult,
    InvoiceCalculationResult,
    # Invoice calculation models
    LineItem,
    # Processing models
    ProcessingResult,
    ProcessingStatus,
    # Exception classes
    TransactionProcessingError,
    TransactionValidationError,
    # Validation models
    ValidationError,
    ValidationResult,
)
from .validator import TransactionValidator

# Package metadata
__version__ = "1.0.0"
__author__ = "UFlow Development Team"

# Define public API
__all__ = [
    # Core service classes
    "TransactionReader",
    "TransactionValidator",
    "TransactionProcessor",
    "BatchProcessingService",
    # Invoicing services
    "InvoiceCalculationEngine",
    "InvoicePreviewService",
    # Validation types
    "ValidationError",
    "ValidationResult",
    "BatchValidationResult",
    # Processing types
    "ProcessingResult",
    "BatchProcessingResult",
    "ProcessingStatus",
    # Invoice calculation types
    "LineItem",
    "InvoiceCalculationResult",
    "AppliedRule",
    # Batch processing types
    "BatchConfiguration",
    "BatchProgress",
    "BatchStatistics",
    # Exception classes
    "TransactionProcessingError",
    "TransactionValidationError",
    "BatchProcessingError",
]

# Package-level configuration
DEFAULT_BATCH_SIZE = 100
DEFAULT_MAX_WORKERS = 4
DEFAULT_PROCESSING_TIMEOUT = 300  # 5 minutes
DEFAULT_RETRY_ATTEMPTS = 3


# Processing status constants
class ProcessingStatuses:
    """Constants for processing status values"""

    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"
    SKIPPED = "skipped"


# Validation error codes
class ValidationErrorCodes:
    """Constants for validation error codes"""

    MISSING_FIELD = "missing_field"
    INVALID_FORMAT = "invalid_format"
    INVALID_VALUE = "invalid_value"
    BUSINESS_RULE_VIOLATION = "business_rule_violation"
    DUPLICATE_TRANSACTION = "duplicate_transaction"
    CLIENT_NOT_FOUND = "client_not_found"
    POLICY_NOT_ACTIVE = "policy_not_active"
    RULE_NOT_VALIDATED = "rule_not_validated"


# Processing error codes
class ProcessingErrorCodes:
    """Constants for processing error codes"""

    DATABASE_ERROR = "database_error"
    VALIDATION_FAILED = "validation_failed"
    CALCULATION_FAILED = "calculation_failed"
    EXTERNAL_SERVICE_ERROR = "external_service_error"
    TIMEOUT_ERROR = "timeout_error"
    CONFIGURATION_ERROR = "configuration_error"


def get_package_info():
    """Get package information and configuration"""
    return {
        "name": "transactions",
        "version": __version__,
        "author": __author__,
        "description": "Transaction processing services for UFlow Invoicing System",
        "services": [
            "TransactionReader",
            "TransactionValidator",
            "TransactionProcessor",
            "BatchProcessingService",
            "InvoiceCalculationEngine",
            "InvoicePreviewService",
        ],
        "default_config": {
            "batch_size": DEFAULT_BATCH_SIZE,
            "max_workers": DEFAULT_MAX_WORKERS,
            "processing_timeout": DEFAULT_PROCESSING_TIMEOUT,
            "retry_attempts": DEFAULT_RETRY_ATTEMPTS,
        },
    }
