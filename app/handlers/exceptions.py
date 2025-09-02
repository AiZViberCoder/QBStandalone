"""
Exception handlers module - Extracted from main.py God Object
Handles all custom exception handling with proper error responses
"""

import time

import redis.exceptions
import structlog
from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.config.settings import settings
from app.database.connection import (
    DatabaseConnectionError,
    ExternalDatabaseError,
)
from app.exceptions import (
    AuthenticationException,
    AuthorizationException,
    BaseCustomException,
    ConfigurationException,
    LLMServiceException,
    QuickBooksException,
    RateLimitException,
    ResourceNotFoundException,
    TimeoutException,
    ValidationException,
)

logger = structlog.get_logger(__name__)


def setup_exception_handlers(app: FastAPI):
    """Setup all global exception handlers"""

    @app.exception_handler(BaseCustomException)
    async def custom_exception_handler(request: Request, exc: BaseCustomException):
        """Handle custom application exceptions"""
        logger.error(
            "Custom exception",
            error=exc.error_code,
            message=exc.message,
            category=exc.category.value,
            details=exc.details,
            url=str(request.url),
            method=request.method,
            exc_info=True,
        )

        return JSONResponse(
            status_code=exc.http_status,
            content={
                "error": exc.error_code,
                "message": exc.message,
                "category": exc.category.value,
                "details": exc.details if settings.is_debug() else {},
                "suggestions": exc.suggestions,
                "timestamp": time.time(),
                "request_id": id(request),
            },
        )

    @app.exception_handler(QuickBooksException)
    async def quickbooks_exception_handler(request: Request, exc: QuickBooksException):
        """Handle QuickBooks API exceptions"""
        logger.error(
            "QuickBooks API error",
            error=exc.error_code,
            details=exc.details,
            url=str(request.url),
            method=request.method,
            exc_info=True,
        )

        return JSONResponse(
            status_code=exc.http_status,
            content={
                "error": "QuickBooks service unavailable",
                "message": "Unable to communicate with QuickBooks",
                "details": exc.details if settings.is_debug() else {},
                "suggestions": exc.suggestions,
                "timestamp": time.time(),
                "request_id": id(request),
            },
        )

    @app.exception_handler(LLMServiceException)
    async def llm_service_exception_handler(request: Request, exc: LLMServiceException):
        """Handle LLM service exceptions"""
        logger.error(
            "LLM service error",
            error=exc.error_code,
            details=exc.details,
            url=str(request.url),
            method=request.method,
            exc_info=True,
        )

        return JSONResponse(
            status_code=exc.http_status,
            content={
                "error": "Policy interpretation service unavailable",
                "message": "Unable to process policy interpretation",
                "details": exc.details if settings.is_debug() else {},
                "suggestions": exc.suggestions,
                "timestamp": time.time(),
                "request_id": id(request),
            },
        )

    @app.exception_handler(AuthenticationException)
    async def authentication_exception_handler(
        request: Request, exc: AuthenticationException
    ):
        """Handle authentication exceptions"""
        logger.warning(
            "Authentication error",
            error=exc.error_code,
            url=str(request.url),
            method=request.method,
        )

        return JSONResponse(
            status_code=exc.http_status,
            content={
                "error": "Authentication required",
                "message": exc.message,
                "suggestions": ["Provide valid authentication credentials"],
                "timestamp": time.time(),
                "request_id": id(request),
            },
        )

    @app.exception_handler(AuthorizationException)
    async def authorization_exception_handler(
        request: Request, exc: AuthorizationException
    ):
        """Handle authorization exceptions"""
        logger.warning(
            "Authorization error",
            error=exc.error_code,
            details=exc.details,
            url=str(request.url),
            method=request.method,
        )

        return JSONResponse(
            status_code=exc.http_status,
            content={
                "error": "Access denied",
                "message": exc.message,
                "suggestions": exc.suggestions,
                "timestamp": time.time(),
                "request_id": id(request),
            },
        )

    @app.exception_handler(ResourceNotFoundException)
    async def resource_not_found_exception_handler(
        request: Request, exc: ResourceNotFoundException
    ):
        """Handle resource not found exceptions"""
        logger.info(
            "Resource not found",
            error=exc.error_code,
            details=exc.details,
            url=str(request.url),
            method=request.method,
        )

        return JSONResponse(
            status_code=exc.http_status,
            content={
                "error": "Resource not found",
                "message": exc.message,
                "details": exc.details,
                "suggestions": exc.suggestions,
                "timestamp": time.time(),
                "request_id": id(request),
            },
        )

    @app.exception_handler(ValidationException)
    async def validation_exception_handler(request: Request, exc: ValidationException):
        """Handle validation exceptions"""
        logger.warning(
            "Validation error",
            error=exc.error_code,
            details=exc.details,
            url=str(request.url),
            method=request.method,
        )

        return JSONResponse(
            status_code=exc.http_status,
            content={
                "error": "Validation error",
                "message": exc.message,
                "details": exc.details,
                "suggestions": exc.suggestions,
                "timestamp": time.time(),
                "request_id": id(request),
            },
        )

    @app.exception_handler(RateLimitException)
    async def rate_limit_exception_handler(request: Request, exc: RateLimitException):
        """Handle rate limit exceptions"""
        logger.warning(
            "Rate limit exceeded",
            error=exc.error_code,
            details=exc.details,
            url=str(request.url),
            method=request.method,
        )

        return JSONResponse(
            status_code=exc.http_status,
            content={
                "error": "Rate limit exceeded",
                "message": exc.message,
                "details": exc.details,
                "suggestions": exc.suggestions,
                "retry_after": exc.details.get("retry_after"),
                "timestamp": time.time(),
                "request_id": id(request),
            },
        )

    @app.exception_handler(TimeoutException)
    async def timeout_exception_handler(request: Request, exc: TimeoutException):
        """Handle timeout exceptions"""
        logger.error(
            "Operation timeout",
            error=exc.error_code,
            details=exc.details,
            url=str(request.url),
            method=request.method,
        )

        return JSONResponse(
            status_code=exc.http_status,
            content={
                "error": "Operation timeout",
                "message": exc.message,
                "details": exc.details,
                "suggestions": exc.suggestions,
                "timestamp": time.time(),
                "request_id": id(request),
            },
        )

    @app.exception_handler(ConfigurationException)
    async def configuration_exception_handler(
        request: Request, exc: ConfigurationException
    ):
        """Handle configuration exceptions"""
        logger.error(
            "Configuration error",
            error=exc.error_code,
            details=exc.details,
            url=str(request.url),
            method=request.method,
            exc_info=True,
        )

        return JSONResponse(
            status_code=exc.http_status,
            content={
                "error": "Configuration error",
                "message": "Service configuration issue"
                if not settings.is_debug()
                else exc.message,
                "details": exc.details if settings.is_debug() else {},
                "suggestions": exc.suggestions
                if settings.is_debug()
                else ["Contact system administrator"],
                "timestamp": time.time(),
                "request_id": id(request),
            },
        )

    @app.exception_handler(DatabaseConnectionError)
    async def database_connection_exception_handler(
        request: Request, exc: DatabaseConnectionError
    ):
        """Handle database connection errors"""
        logger.error(
            "Database connection error",
            error=str(exc),
            url=str(request.url),
            method=request.method,
            exc_info=True,
        )

        # Generic error message for production
        detail = "Unable to connect to database"
        if settings.is_debug():
            detail = f"Database connection failed: {str(exc)}"

        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={
                "error": "Database connection error",
                "detail": detail,
                "timestamp": time.time(),
                "request_id": id(request),
            },
        )

    @app.exception_handler(ExternalDatabaseError)
    async def external_database_exception_handler(
        request: Request, exc: ExternalDatabaseError
    ):
        """Handle external database errors"""
        logger.error(
            "External database error",
            error=str(exc),
            url=str(request.url),
            method=request.method,
            exc_info=True,
        )

        detail = "Unable to access external transaction data"
        if settings.is_debug():
            detail = f"External database error: {str(exc)}"

        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={
                "error": "External database error",
                "detail": detail,
                "timestamp": time.time(),
                "request_id": id(request),
            },
        )

    @app.exception_handler(redis.exceptions.RedisError)
    async def redis_exception_handler(
        request: Request, exc: redis.exceptions.RedisError
    ):
        """Handle Redis connection errors"""
        logger.error(
            "Redis connection error",
            error=str(exc),
            url=str(request.url),
            method=request.method,
            exc_info=True,
        )

        detail = "Unable to connect to cache service"
        if settings.is_debug():
            detail = f"Redis error: {str(exc)}"

        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={
                "error": "Cache service error",
                "detail": detail,
                "timestamp": time.time(),
                "request_id": id(request),
            },
        )

    @app.exception_handler(SQLAlchemyError)
    async def sqlalchemy_exception_handler(request: Request, exc: SQLAlchemyError):
        """Handle SQLAlchemy database errors"""
        logger.error(
            "Database operation error",
            error=str(exc),
            url=str(request.url),
            method=request.method,
            exc_info=True,
        )

        # Never expose SQLAlchemy details in production
        detail = "An error occurred while processing your request"
        if settings.is_debug():
            detail = f"Database operation failed: {str(exc)}"

        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={
                "error": "Database operation failed",
                "detail": detail,
                "timestamp": time.time(),
                "request_id": id(request),
            },
        )

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(
        request: Request, exc: RequestValidationError
    ):
        """Handle request validation errors"""
        logger.warning(
            "Request validation error",
            errors=exc.errors(),
            url=str(request.url),
            method=request.method,
        )

        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content={
                "error": "Validation error",
                "detail": exc.errors(),
                "timestamp": time.time(),
                "request_id": id(request),
            },
        )

    @app.exception_handler(StarletteHTTPException)
    async def http_exception_handler(request: Request, exc: StarletteHTTPException):
        """Handle HTTP exceptions"""
        logger.warning(
            "HTTP exception",
            status_code=exc.status_code,
            detail=exc.detail,
            url=str(request.url),
            method=request.method,
        )

        return JSONResponse(
            status_code=exc.status_code,
            content={
                "error": "HTTP error",
                "detail": exc.detail,
                "timestamp": time.time(),
                "request_id": id(request),
            },
        )

    @app.exception_handler(Exception)
    async def general_exception_handler(request: Request, exc: Exception):
        """Handle all unhandled exceptions"""
        logger.error(
            "Unhandled exception",
            error=str(exc),
            error_type=type(exc).__name__,
            url=str(request.url),
            method=request.method,
            exc_info=True,
        )

        # Generic error in production, detailed in debug
        detail = "An unexpected error occurred"
        if settings.is_debug():
            detail = f"Unhandled exception: {str(exc)}"

        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={
                "error": "Internal server error",
                "detail": detail,
                "timestamp": time.time(),
                "request_id": id(request),
            },
        )
