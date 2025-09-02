"""
Exception handling module for the UFlow Invoicing System.

This module provides custom exception classes and utilities for
consistent error handling throughout the application.
"""

from .custom_exceptions import (
    # Authentication & authorization exceptions
    AuthenticationException,
    AuthorizationException,
    # Base exceptions
    BaseCustomException,
    # Business logic exceptions
    BusinessLogicException,
    # Configuration exceptions
    ConfigurationException,
    DatabaseConnectionException,
    ErrorCategory,
    # External service exceptions
    ExternalServiceException,
    InsufficientDataException,
    InvalidInvoiceDataException,
    InvalidPolicyException,
    InvalidTransactionDataException,
    InvoiceCalculationException,
    LLMServiceException,
    PolicyNotApplicableException,
    QuickBooksException,
    # Rate limiting & timeout exceptions
    RateLimitException,
    ResourceConflictException,
    # Resource exceptions
    ResourceNotFoundException,
    TimeoutException,
    # Validation exceptions
    ValidationException,
    # Utility functions
    create_http_exception_from_custom,
    get_exception_for_category,
)

__all__ = [
    # Base exceptions
    "BaseCustomException",
    "ErrorCategory",
    # Validation exceptions
    "ValidationException",
    "InvalidTransactionDataException",
    "InvalidPolicyException",
    "InvalidInvoiceDataException",
    # Business logic exceptions
    "BusinessLogicException",
    "InsufficientDataException",
    "PolicyNotApplicableException",
    "InvoiceCalculationException",
    # External service exceptions
    "ExternalServiceException",
    "QuickBooksException",
    "LLMServiceException",
    "DatabaseConnectionException",
    # Authentication & authorization exceptions
    "AuthenticationException",
    "AuthorizationException",
    # Resource exceptions
    "ResourceNotFoundException",
    "ResourceConflictException",
    # Rate limiting & timeout exceptions
    "RateLimitException",
    "TimeoutException",
    # Configuration exceptions
    "ConfigurationException",
    # Utility functions
    "create_http_exception_from_custom",
    "get_exception_for_category",
]
