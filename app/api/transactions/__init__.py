"""
Transactions API package for transaction processing endpoints.

This package provides FastAPI routers and dependencies for:
- Transaction processing operations and monitoring
- Batch processing control and status
- Transaction validation and error handling
- Processing configuration management

The package exports routers and dependencies for integration with the main FastAPI application.
"""

from .dependencies import (
    TransactionProcessingError,
    TransactionValidationError,
    get_batch_config,
    get_batch_service,
    get_calculation_engine,
    get_processing_config,
    get_transaction_processor,
    get_transaction_reader,
    get_transaction_validator,
    validate_batch_size,
    validate_client_exists,
    validate_date_range,
)
from .processing import router as processing_router

# API-level configuration
API_PREFIX = "/api/transactions"
API_TAGS = ["Transaction Processing"]

# Router exports for main application
__all__ = [
    "processing_router",
    "get_transaction_reader",
    "get_transaction_validator",
    "get_transaction_processor",
    "get_batch_service",
    "get_calculation_engine",
    "get_processing_config",
    "get_batch_config",
    "validate_client_exists",
    "validate_date_range",
    "validate_batch_size",
    "TransactionProcessingError",
    "TransactionValidationError",
    "API_PREFIX",
    "API_TAGS",
]
