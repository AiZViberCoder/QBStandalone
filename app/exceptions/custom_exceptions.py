"""
Custom exception classes for the UFlow Invoicing System.

This module defines specific exception classes that provide better error
handling, logging, and user feedback throughout the application.
"""

from enum import Enum
from typing import Any, Dict, List, Optional


class ErrorCategory(str, Enum):
    """Categories for error classification"""

    VALIDATION = "validation"
    AUTHENTICATION = "authentication"
    AUTHORIZATION = "authorization"
    BUSINESS_LOGIC = "business_logic"
    EXTERNAL_SERVICE = "external_service"
    DATABASE = "database"
    CONFIGURATION = "configuration"
    RATE_LIMIT = "rate_limit"
    TIMEOUT = "timeout"
    NOT_FOUND = "not_found"
    CONFLICT = "conflict"


class BaseCustomException(Exception):
    """Base exception class with enhanced error information"""

    def __init__(
        self,
        message: str,
        category: ErrorCategory = ErrorCategory.BUSINESS_LOGIC,
        error_code: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None,
        context: Optional[Dict[str, Any]] = None,
        suggestions: Optional[List[str]] = None,
        http_status: int = 500,
    ):
        super().__init__(message)
        self.message = message
        self.category = category
        self.error_code = error_code or self.__class__.__name__
        self.details = details or {}
        self.context = context or {}
        self.suggestions = suggestions or []
        self.http_status = http_status

    def to_dict(self) -> Dict[str, Any]:
        """Convert exception to dictionary for API responses"""
        return {
            "error": self.error_code,
            "message": self.message,
            "category": self.category.value,
            "details": self.details,
            "context": self.context,
            "suggestions": self.suggestions,
        }


# =============================================================================
# VALIDATION EXCEPTIONS
# =============================================================================


class ValidationException(BaseCustomException):
    """Base class for validation errors"""

    def __init__(
        self, message: str, field: Optional[str] = None, value: Any = None, **kwargs
    ):
        super().__init__(
            message, category=ErrorCategory.VALIDATION, http_status=400, **kwargs
        )
        if field:
            self.details["field"] = field
        if value is not None:
            self.details["invalid_value"] = str(value)


class InvalidTransactionDataException(ValidationException):
    """Raised when transaction data is invalid"""

    def __init__(self, transaction_id: str, errors: List[str], **kwargs):
        message = f"Invalid transaction data for transaction {transaction_id}"
        super().__init__(
            message,
            error_code="INVALID_TRANSACTION_DATA",
            details={"transaction_id": transaction_id, "validation_errors": errors},
            **kwargs,
        )


class InvalidPolicyException(ValidationException):
    """Raised when policy data is invalid"""

    def __init__(self, policy_id: str, errors: List[str], **kwargs):
        message = f"Invalid policy configuration for policy {policy_id}"
        super().__init__(
            message,
            error_code="INVALID_POLICY",
            details={"policy_id": policy_id, "validation_errors": errors},
            **kwargs,
        )


class InvalidInvoiceDataException(ValidationException):
    """Raised when invoice data is invalid"""

    def __init__(self, invoice_id: str, errors: List[str], **kwargs):
        message = f"Invalid invoice data for invoice {invoice_id}"
        super().__init__(
            message,
            error_code="INVALID_INVOICE_DATA",
            details={"invoice_id": invoice_id, "validation_errors": errors},
            **kwargs,
        )


# =============================================================================
# BUSINESS LOGIC EXCEPTIONS
# =============================================================================


class BusinessLogicException(BaseCustomException):
    """Base class for business logic errors"""

    def __init__(self, message: str, **kwargs):
        super().__init__(
            message, category=ErrorCategory.BUSINESS_LOGIC, http_status=400, **kwargs
        )


class InsufficientDataException(BusinessLogicException):
    """Raised when there's insufficient data to perform an operation"""

    def __init__(self, resource: str, required_data: List[str], **kwargs):
        message = f"Insufficient data for {resource}"
        super().__init__(
            message,
            error_code="INSUFFICIENT_DATA",
            details={"resource": resource, "required_data": required_data},
            suggestions=[
                f"Ensure all required data is provided for {resource}",
                "Check data completeness before processing",
            ],
            **kwargs,
        )


class PolicyNotApplicableException(BusinessLogicException):
    """Raised when a policy cannot be applied to given data"""

    def __init__(self, policy_id: str, reason: str, **kwargs):
        message = f"Policy {policy_id} is not applicable: {reason}"
        super().__init__(
            message,
            error_code="POLICY_NOT_APPLICABLE",
            details={"policy_id": policy_id, "reason": reason},
            suggestions=[
                "Check policy conditions and data compatibility",
                "Verify policy is active and properly configured",
            ],
            **kwargs,
        )


class InvoiceCalculationException(BusinessLogicException):
    """Raised when invoice calculation fails"""

    def __init__(self, client_id: str, reason: str, **kwargs):
        message = f"Invoice calculation failed for client {client_id}: {reason}"
        super().__init__(
            message,
            error_code="INVOICE_CALCULATION_FAILED",
            details={"client_id": client_id, "reason": reason},
            **kwargs,
        )


# =============================================================================
# EXTERNAL SERVICE EXCEPTIONS
# =============================================================================


class ExternalServiceException(BaseCustomException):
    """Base class for external service errors"""

    def __init__(self, service_name: str, message: str, **kwargs):
        super().__init__(
            message, category=ErrorCategory.EXTERNAL_SERVICE, http_status=502, **kwargs
        )
        self.details["service_name"] = service_name


class QuickBooksException(ExternalServiceException):
    """Raised when QuickBooks operations fail"""

    def __init__(
        self, operation: str, error_details: Optional[Dict[str, Any]] = None, **kwargs
    ):
        message = f"QuickBooks {operation} operation failed"
        super().__init__(
            "QuickBooks",
            message,
            error_code="QUICKBOOKS_ERROR",
            details={"operation": operation, **(error_details or {})},
            suggestions=[
                "Check QuickBooks API credentials",
                "Verify QuickBooks service availability",
                "Review rate limiting and retry logic",
            ],
            **kwargs,
        )


class LLMServiceException(ExternalServiceException):
    """Raised when LLM service operations fail"""

    def __init__(
        self, operation: str, error_details: Optional[Dict[str, Any]] = None, **kwargs
    ):
        message = f"LLM service {operation} operation failed"
        super().__init__(
            "LLM Service",
            message,
            error_code="LLM_SERVICE_ERROR",
            details={"operation": operation, **(error_details or {})},
            suggestions=[
                "Check LLM service availability",
                "Verify API credentials and configuration",
                "Review input data format and size limits",
            ],
            **kwargs,
        )


class DatabaseConnectionException(ExternalServiceException):
    """Raised when database connection fails"""

    def __init__(
        self,
        database_name: str,
        error_details: Optional[Dict[str, Any]] = None,
        **kwargs,
    ):
        message = f"Database connection failed for {database_name}"
        super().__init__(
            database_name,
            message,
            error_code="DATABASE_CONNECTION_ERROR",
            category=ErrorCategory.DATABASE,
            details=error_details or {},
            suggestions=[
                "Check database server availability",
                "Verify connection credentials",
                "Review network connectivity",
            ],
            **kwargs,
        )


# =============================================================================
# AUTHENTICATION & AUTHORIZATION EXCEPTIONS
# =============================================================================


class AuthenticationException(BaseCustomException):
    """Raised when authentication fails"""

    def __init__(self, message: str = "Authentication required", **kwargs):
        super().__init__(
            message,
            category=ErrorCategory.AUTHENTICATION,
            error_code="AUTHENTICATION_REQUIRED",
            http_status=401,
            suggestions=[
                "Provide valid authentication credentials",
                "Check if authentication token is expired",
            ],
            **kwargs,
        )


class AuthorizationException(BaseCustomException):
    """Raised when authorization fails"""

    def __init__(self, resource: str, action: str, **kwargs):
        message = f"Access denied for {action} on {resource}"
        super().__init__(
            message,
            category=ErrorCategory.AUTHORIZATION,
            error_code="ACCESS_DENIED",
            http_status=403,
            details={"resource": resource, "action": action},
            suggestions=[
                "Contact administrator for proper permissions",
                "Verify role and scope assignments",
            ],
            **kwargs,
        )


# =============================================================================
# RESOURCE EXCEPTIONS
# =============================================================================


class ResourceNotFoundException(BaseCustomException):
    """Raised when a requested resource is not found"""

    def __init__(self, resource_type: str, resource_id: str, **kwargs):
        message = f"{resource_type} with ID {resource_id} not found"
        super().__init__(
            message,
            category=ErrorCategory.NOT_FOUND,
            error_code="RESOURCE_NOT_FOUND",
            http_status=404,
            details={"resource_type": resource_type, "resource_id": resource_id},
            suggestions=[
                f"Verify {resource_type} ID is correct",
                f"Check if {resource_type} exists in the system",
            ],
            **kwargs,
        )


class ResourceConflictException(BaseCustomException):
    """Raised when a resource conflict occurs"""

    def __init__(self, resource_type: str, conflict_reason: str, **kwargs):
        message = f"{resource_type} conflict: {conflict_reason}"
        super().__init__(
            message,
            category=ErrorCategory.CONFLICT,
            error_code="RESOURCE_CONFLICT",
            http_status=409,
            details={
                "resource_type": resource_type,
                "conflict_reason": conflict_reason,
            },
            **kwargs,
        )


# =============================================================================
# RATE LIMITING & TIMEOUTS
# =============================================================================


class RateLimitException(BaseCustomException):
    """Raised when rate limit is exceeded"""

    def __init__(self, service: str, retry_after: Optional[int] = None, **kwargs):
        message = f"Rate limit exceeded for {service}"
        super().__init__(
            message,
            category=ErrorCategory.RATE_LIMIT,
            error_code="RATE_LIMIT_EXCEEDED",
            http_status=429,
            details={"service": service, "retry_after": retry_after},
            suggestions=[
                "Wait before making additional requests",
                "Implement exponential backoff in client code",
            ],
            **kwargs,
        )


class TimeoutException(BaseCustomException):
    """Raised when an operation times out"""

    def __init__(self, operation: str, timeout_duration: int, **kwargs):
        message = f"Operation {operation} timed out after {timeout_duration} seconds"
        super().__init__(
            message,
            category=ErrorCategory.TIMEOUT,
            error_code="OPERATION_TIMEOUT",
            http_status=408,
            details={"operation": operation, "timeout_duration": timeout_duration},
            suggestions=[
                "Increase timeout duration if appropriate",
                "Check operation efficiency",
                "Consider breaking operation into smaller chunks",
            ],
            **kwargs,
        )


# =============================================================================
# CONFIGURATION EXCEPTIONS
# =============================================================================


class ConfigurationException(BaseCustomException):
    """Raised when configuration is invalid or missing"""

    def __init__(self, setting: str, issue: str, **kwargs):
        message = f"Configuration error for {setting}: {issue}"
        super().__init__(
            message,
            category=ErrorCategory.CONFIGURATION,
            error_code="CONFIGURATION_ERROR",
            http_status=500,
            details={"setting": setting, "issue": issue},
            suggestions=[
                f"Check {setting} configuration",
                "Verify environment variables are set",
                "Review configuration file syntax",
            ],
            **kwargs,
        )


# =============================================================================
# UTILITY FUNCTIONS
# =============================================================================


def create_http_exception_from_custom(exception: BaseCustomException):
    """Create FastAPI HTTPException from custom exception"""
    from fastapi import HTTPException

    return HTTPException(
        status_code=exception.http_status,
        detail={
            "error": exception.error_code,
            "message": exception.message,
            "category": exception.category.value,
            "details": exception.details,
            "suggestions": exception.suggestions,
        },
    )


def get_exception_for_category(
    category: ErrorCategory, message: str, **kwargs
) -> BaseCustomException:
    """Factory function to create appropriate exception for category"""

    exception_map = {
        ErrorCategory.VALIDATION: ValidationException,
        ErrorCategory.BUSINESS_LOGIC: BusinessLogicException,
        ErrorCategory.EXTERNAL_SERVICE: ExternalServiceException,
        ErrorCategory.AUTHENTICATION: AuthenticationException,
        ErrorCategory.AUTHORIZATION: AuthorizationException,
        ErrorCategory.NOT_FOUND: ResourceNotFoundException,
        ErrorCategory.CONFLICT: ResourceConflictException,
        ErrorCategory.RATE_LIMIT: RateLimitException,
        ErrorCategory.TIMEOUT: TimeoutException,
        ErrorCategory.CONFIGURATION: ConfigurationException,
    }

    exception_class = exception_map.get(category, BaseCustomException)

    # Handle special cases that require specific parameters
    if category == ErrorCategory.NOT_FOUND and "resource_type" not in kwargs:
        kwargs.update({"resource_type": "Resource", "resource_id": "unknown"})
    elif category == ErrorCategory.AUTHORIZATION and "resource" not in kwargs:
        kwargs.update({"resource": "resource", "action": "access"})
    elif category == ErrorCategory.RATE_LIMIT and "service" not in kwargs:
        kwargs.update({"service": "service"})
    elif category == ErrorCategory.TIMEOUT and "operation" not in kwargs:
        kwargs.update({"operation": "operation", "timeout_duration": 30})
    elif category == ErrorCategory.CONFIGURATION and "setting" not in kwargs:
        kwargs.update({"setting": "setting", "issue": "missing or invalid"})

    return exception_class(message, **kwargs)
