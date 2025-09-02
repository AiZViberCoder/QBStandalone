"""
FastAPI dependencies for transaction processing services and validation.

This module provides dependency injection for transaction processing services,
authentication, configuration, and health checks. It implements singleton
patterns for service instances and provides clean interfaces for API endpoints.
"""

import logging
import time
from datetime import date
from functools import lru_cache
from typing import Annotated, Any, Dict, Optional

import redis
from fastapi import Depends, HTTPException, Path, Query, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.config.settings import settings
from app.database.connection import (
    cache_exists,
    cache_get,
    get_async_external_session,
    get_async_local_session,
    get_redis_client,
)
from app.database.repositories import (
    client_policy_repo,
    interpreted_rule_repo,
)

# Configure logging
logger = logging.getLogger(__name__)

# Security scheme for optional authentication
security = HTTPBearer(auto_error=False)

# Service instance cache
_service_instances: Dict[str, Any] = {}


class TransactionProcessingError(Exception):
    """Base exception for transaction processing errors"""

    pass


class TransactionValidationError(TransactionProcessingError):
    """Exception for transaction validation errors"""

    pass


class TransactionConfigurationError(TransactionProcessingError):
    """Exception for transaction processing configuration errors"""

    pass


class TransactionConnectivityError(TransactionProcessingError):
    """Exception for transaction processing connectivity errors"""

    pass


class TransactionRateLimitError(TransactionProcessingError):
    """Exception for transaction processing rate limit errors"""

    pass


# Configuration Dependencies
@lru_cache(maxsize=1)
def get_processing_config() -> Dict[str, Any]:
    """
    Get transaction processing configuration with caching.

    Returns:
        Dict[str, Any]: Processing configuration dictionary

    Raises:
        TransactionConfigurationError: If configuration is invalid
    """
    try:
        config = {
            "batch_size": settings.app.batch_size,
            "max_workers": settings.app.max_workers,
            "processing_timeout": settings.app.processing_timeout,
            "environment": settings.app.environment,
            "debug": settings.app.debug,
            "log_level": settings.app.log_level,
        }

        # Validate required configuration
        if config["batch_size"] <= 0:
            raise TransactionConfigurationError("Batch size must be positive")

        if config["max_workers"] <= 0:
            raise TransactionConfigurationError("Max workers must be positive")

        if config["processing_timeout"] <= 0:
            raise TransactionConfigurationError("Processing timeout must be positive")

        return config
    except Exception as e:
        logger.error(f"Failed to get processing configuration: {e}")
        raise TransactionConfigurationError(
            f"Invalid processing configuration: {e}"
        ) from e


@lru_cache(maxsize=1)
def get_batch_config() -> Dict[str, Any]:
    """
    Get batch processing configuration with caching.

    Returns:
        Dict[str, Any]: Batch processing configuration
    """
    return {
        "default_batch_size": settings.app.batch_size,
        "max_batch_size": min(settings.app.batch_size * 10, 1000),
        "min_batch_size": 1,
        "concurrent_batches": settings.app.max_workers,
        "batch_timeout_seconds": settings.app.processing_timeout,
        "retry_attempts": 3,
        "retry_delay_seconds": 5,
        "memory_limit_mb": 512,
    }


def get_environment_config() -> Dict[str, Any]:
    """
    Get environment-specific configuration.

    Returns:
        Dict[str, Any]: Environment configuration (development vs production)
    """
    return {
        "environment": settings.app.environment,
        "is_development": settings.app.environment == "development",
        "is_production": settings.app.environment == "production",
        "is_staging": settings.app.environment == "staging",
        "debug_enabled": settings.app.debug,
        "log_level": settings.app.log_level,
    }


# Database Dependencies
async def get_external_db_session():
    """
    Get async external database session for transaction reading.

    Returns:
        AsyncSession: External database session

    Raises:
        TransactionConnectivityError: If external database is not available
    """
    try:
        async with get_async_external_session() as session:
            yield session
    except Exception as e:
        logger.error(f"Failed to get external database session: {e}")
        raise TransactionConnectivityError(f"External database unavailable: {e}") from e


async def get_local_db_session():
    """
    Get async local database session for processing data.

    Returns:
        AsyncSession: Local database session

    Raises:
        TransactionConnectivityError: If local database is not available
    """
    try:
        async with get_async_local_session() as session:
            yield session
    except Exception as e:
        logger.error(f"Failed to get local database session: {e}")
        raise TransactionConnectivityError(f"Local database unavailable: {e}") from e


# Service Dependencies
def get_transaction_reader():
    """
    Get or create TransactionReader instance (singleton).

    Returns:
        TransactionReader: Transaction reader instance

    Raises:
        TransactionConfigurationError: If reader initialization fails
    """
    if "transaction_reader" not in _service_instances:
        try:
            # Import here to avoid circular imports
            from app.services.transactions.reader import TransactionReader

            _service_instances["transaction_reader"] = TransactionReader()
            logger.info("TransactionReader instance created")

        except Exception as e:
            logger.error(f"Failed to create TransactionReader: {e}")
            raise TransactionConfigurationError(
                f"Transaction reader initialization failed: {e}"
            ) from e

    return _service_instances["transaction_reader"]


def get_transaction_validator():
    """
    Get or create TransactionValidator instance (singleton).

    Returns:
        TransactionValidator: Transaction validator instance

    Raises:
        TransactionConfigurationError: If validator initialization fails
    """
    if "transaction_validator" not in _service_instances:
        try:
            # Import here to avoid circular imports
            from app.services.transactions.validator import TransactionValidator

            _service_instances["transaction_validator"] = TransactionValidator()
            logger.info("TransactionValidator instance created")

        except Exception as e:
            logger.error(f"Failed to create TransactionValidator: {e}")
            raise TransactionConfigurationError(
                f"Transaction validator initialization failed: {e}"
            ) from e

    return _service_instances["transaction_validator"]


def get_transaction_processor():
    """
    Get or create TransactionProcessor instance (singleton).

    Returns:
        TransactionProcessor: Transaction processor instance

    Raises:
        TransactionConfigurationError: If processor initialization fails
    """
    if "transaction_processor" not in _service_instances:
        try:
            # Import here to avoid circular imports
            from app.services.transactions.processor import TransactionProcessor

            reader = get_transaction_reader()
            validator = get_transaction_validator()
            calculation_engine = get_calculation_engine()

            _service_instances["transaction_processor"] = TransactionProcessor(
                reader=reader,
                validator=validator,
                calculation_engine=calculation_engine,
            )
            logger.info("TransactionProcessor instance created")

        except Exception as e:
            logger.error(f"Failed to create TransactionProcessor: {e}")
            raise TransactionConfigurationError(
                f"Transaction processor initialization failed: {e}"
            ) from e

    return _service_instances["transaction_processor"]


def get_batch_service():
    """
    Get or create BatchProcessingService instance (singleton).

    Returns:
        BatchProcessingService: Batch processing service instance

    Raises:
        TransactionConfigurationError: If batch service initialization fails
    """
    if "batch_service" not in _service_instances:
        try:
            # Import here to avoid circular imports
            from app.services.transactions.batch_service import BatchProcessingService

            processor = get_transaction_processor()

            _service_instances["batch_service"] = BatchProcessingService(
                processor=processor, config=get_batch_config()
            )
            logger.info("BatchProcessingService instance created")

        except Exception as e:
            logger.error(f"Failed to create BatchProcessingService: {e}")
            raise TransactionConfigurationError(
                f"Batch service initialization failed: {e}"
            ) from e

    return _service_instances["batch_service"]


def get_calculation_engine():
    """
    Get or create InvoiceCalculationEngine instance (singleton).

    Returns:
        InvoiceCalculationEngine: Invoice calculation engine instance

    Raises:
        TransactionConfigurationError: If calculation engine initialization fails
    """
    if "calculation_engine" not in _service_instances:
        try:
            # Import here to avoid circular imports
            from app.services.invoicing.calculation_engine import (
                InvoiceCalculationEngine,
            )

            _service_instances["calculation_engine"] = InvoiceCalculationEngine()
            logger.info("InvoiceCalculationEngine instance created")

        except Exception as e:
            logger.error(f"Failed to create InvoiceCalculationEngine: {e}")
            raise TransactionConfigurationError(
                f"Calculation engine initialization failed: {e}"
            ) from e

    return _service_instances["calculation_engine"]


# Validation Dependencies
async def validate_client_exists(
    client_id: str = Path(..., description="Client ID to validate"),
) -> str:
    """
    Dependency that ensures a client has an active policy and validated rules.

    Args:
        client_id: Client ID to validate

    Returns:
        str: Validated client ID

    Raises:
        HTTPException: If client doesn't exist or doesn't have active policy/rules
    """
    try:
        # Check if client has active policy
        active_policy = client_policy_repo.get_active_policy_for_client(client_id)
        if not active_policy:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"No active policy found for client {client_id}",
            )

        # Check if client has validated interpreted rules
        validated_rule = interpreted_rule_repo.get_validated_rules_for_client(client_id)
        if not validated_rule:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"No validated billing rules found for client {client_id}. "
                "Please ensure policy interpretation is complete.",
            )

        logger.debug(f"Client {client_id} validation successful")
        return client_id

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Client validation error for {client_id}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to validate client",
        ) from e


def validate_date_range(
    start_date: Optional[date] = Query(None, description="Start date (YYYY-MM-DD)"),
    end_date: Optional[date] = Query(None, description="End date (YYYY-MM-DD)"),
) -> Dict[str, Optional[date]]:
    """
    Dependency that validates date range parameters.

    Args:
        start_date: Start date for filtering
        end_date: End date for filtering

    Returns:
        Dict[str, Optional[date]]: Validated date range

    Raises:
        HTTPException: If date range is invalid
    """
    try:
        # Validate date range logic
        if start_date and end_date:
            if start_date > end_date:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Start date must be before or equal to end date",
                )

            # Check for reasonable date range (not more than 1 year)
            days_diff = (end_date - start_date).days
            if days_diff > 365:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Date range cannot exceed 365 days",
                )

        # Validate dates are not in the future
        today = date.today()
        if start_date and start_date > today:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Start date cannot be in the future",
            )

        if end_date and end_date > today:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="End date cannot be in the future",
            )

        return {"start_date": start_date, "end_date": end_date}

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Date range validation error: {e}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid date range parameters",
        )


def validate_batch_size(
    batch_size: Optional[int] = Query(
        None, ge=1, le=1000, description="Batch size for processing"
    ),
) -> int:
    """
    Dependency that validates and provides default batch size.

    Args:
        batch_size: Requested batch size

    Returns:
        int: Validated batch size

    Raises:
        HTTPException: If batch size is invalid
    """
    try:
        config = get_batch_config()

        if batch_size is None:
            return config["default_batch_size"]

        # Validate batch size limits
        if batch_size < config["min_batch_size"]:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Batch size must be at least {config['min_batch_size']}",
            )

        if batch_size > config["max_batch_size"]:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Batch size cannot exceed {config['max_batch_size']}",
            )

        return batch_size

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Batch size validation error: {e}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid batch size parameter",
        )


# Authentication Dependencies (Placeholder for future implementation)
async def optional_authentication(
    credentials: Annotated[Optional[HTTPAuthorizationCredentials], Depends(security)],
) -> Optional[Dict[str, Any]]:
    """
    Optional authentication dependency for transaction processing endpoints.

    This is a placeholder for future authentication integration.
    Currently returns None to allow unauthenticated access.

    Args:
        credentials: Optional HTTP Bearer credentials

    Returns:
        Optional[Dict[str, Any]]: User information if authenticated, None otherwise
    """
    if not credentials:
        return None

    # TODO: Implement actual authentication logic
    # For now, return None to allow access
    logger.debug("Authentication placeholder - allowing access")
    return None


async def require_api_key(
    api_key: Optional[str] = Query(
        None, description="API key for external system integration"
    ),
) -> Optional[str]:
    """
    API key validation dependency for external system integration.

    This is a placeholder for future API key authentication.

    Args:
        api_key: API key from query parameter

    Returns:
        Optional[str]: Validated API key
    """
    if not api_key:
        return None

    # TODO: Implement actual API key validation
    # For now, accept any non-empty API key
    logger.debug(f"API key validation placeholder - key provided: {bool(api_key)}")
    return api_key


def require_admin_role(
    user_info: Annotated[Optional[Dict[str, Any]], Depends(optional_authentication)],
) -> Dict[str, Any]:
    """
    Role-based access control dependency for admin operations.

    This is a placeholder for future role-based access control.

    Args:
        user_info: User information from authentication

    Returns:
        Dict[str, Any]: User information with admin role

    Raises:
        HTTPException: If user doesn't have admin role
    """
    # TODO: Implement actual role checking
    # For now, allow all operations
    logger.debug("Admin role validation placeholder - allowing access")
    return user_info or {"role": "admin", "user_id": "system"}


# Caching Dependencies
def get_redis_cache() -> redis.Redis:
    """
    Get Redis client for caching frequently accessed data.

    Returns:
        redis.Redis: Redis client instance

    Raises:
        TransactionConnectivityError: If Redis is not available
    """
    try:
        redis_client = get_redis_client()
        redis_client.ping()  # Test connectivity
        return redis_client
    except Exception as e:
        logger.error(f"Redis connectivity error: {e}")
        raise TransactionConnectivityError(f"Redis cache unavailable: {e}") from e


async def get_cached_client_policy(
    client_id: str, redis_client: Annotated[redis.Redis, Depends(get_redis_cache)]
) -> Optional[Dict[str, Any]]:
    """
    Get cached client policy with fallback to database.

    Args:
        client_id: Client ID
        redis_client: Redis client instance

    Returns:
        Optional[Dict[str, Any]]: Cached client policy data
    """
    try:
        cache_key = f"client_policy:{client_id}"

        # Try cache first
        if cache_exists(cache_key):
            cached_data = cache_get(cache_key)
            if cached_data:
                logger.debug(f"Cache hit for client policy: {client_id}")
                return eval(cached_data)  # Note: In production, use json.loads

        # Fallback to database
        policy = client_policy_repo.get_active_policy_for_client(client_id)
        if policy:
            policy_data = policy.to_dict()
            # Cache for 30 minutes
            redis_client.setex(cache_key, 1800, str(policy_data))
            logger.debug(f"Cached client policy: {client_id}")
            return policy_data

        return None

    except Exception as e:
        logger.warning(f"Error getting cached client policy for {client_id}: {e}")
        # Fallback to direct database access
        try:
            policy = client_policy_repo.get_active_policy_for_client(client_id)
            return policy.to_dict() if policy else None
        except Exception as db_error:
            logger.error(f"Database fallback failed for client {client_id}: {db_error}")
            return None


def invalidate_client_cache(
    client_id: str, redis_client: Annotated[redis.Redis, Depends(get_redis_cache)]
) -> bool:
    """
    Invalidate cached data for a specific client.

    Args:
        client_id: Client ID
        redis_client: Redis client instance

    Returns:
        bool: True if cache was invalidated successfully
    """
    try:
        cache_keys = [
            f"client_policy:{client_id}",
            f"interpreted_rule:{client_id}",
            f"processing_stats:{client_id}",
        ]

        deleted_count = redis_client.delete(*cache_keys)
        logger.info(f"Invalidated {deleted_count} cache entries for client {client_id}")
        return deleted_count > 0

    except Exception as e:
        logger.error(f"Error invalidating cache for client {client_id}: {e}")
        return False


# Health Check Dependencies
async def verify_transaction_services_health() -> Dict[str, Any]:
    """
    Verify transaction processing services health for health checks.

    Returns:
        Dict[str, Any]: Service health status information
    """
    try:
        health_status = {
            "services": {},
            "overall_status": "healthy",
            "timestamp": time.time(),
        }

        # Check each service
        services = [
            ("transaction_reader", get_transaction_reader),
            ("transaction_validator", get_transaction_validator),
            ("transaction_processor", get_transaction_processor),
            ("batch_service", get_batch_service),
            ("calculation_engine", get_calculation_engine),
        ]

        for service_name, service_getter in services:
            try:
                service = service_getter()
                health_status["services"][service_name] = {
                    "status": "healthy",
                    "instance_id": id(service),
                    "class_name": service.__class__.__name__,
                }
            except Exception as e:
                health_status["services"][service_name] = {
                    "status": "unhealthy",
                    "error": str(e),
                }
                health_status["overall_status"] = "unhealthy"

        return health_status

    except Exception as e:
        logger.error(f"Transaction services health check failed: {e}")
        return {"overall_status": "error", "error": str(e), "timestamp": time.time()}


async def check_processing_queue_status() -> Dict[str, Any]:
    """
    Check transaction processing queue status for health checks.

    Returns:
        Dict[str, Any]: Processing queue status information
    """
    try:
        reader = get_transaction_reader()

        # Get unprocessed transaction counts
        total_unprocessed = await reader.count_unprocessed_transactions_async()

        # Check by client if needed
        queue_status = {
            "total_unprocessed": total_unprocessed,
            "status": "normal" if total_unprocessed < 1000 else "high_volume",
            "timestamp": time.time(),
        }

        if total_unprocessed > 5000:
            queue_status["status"] = "critical"
            queue_status["warning"] = "Very high number of unprocessed transactions"
        elif total_unprocessed > 1000:
            queue_status["warning"] = "High number of unprocessed transactions"

        return queue_status

    except Exception as e:
        logger.error(f"Processing queue status check failed: {e}")
        return {"status": "error", "error": str(e), "timestamp": time.time()}


# Error Handling Dependencies
def create_transaction_exception_handlers():
    """
    Create exception handlers for transaction processing errors.

    Returns:
        Dict: Exception handlers for FastAPI
    """
    return {
        TransactionValidationError: lambda request, exc: HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)
        ),
        TransactionConfigurationError: lambda request, exc: HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Transaction processing configuration error: {str(exc)}",
        ),
        TransactionConnectivityError: lambda request, exc: HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Transaction processing service unavailable: {str(exc)}",
        ),
        TransactionRateLimitError: lambda request, exc: HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Transaction processing rate limit exceeded: {str(exc)}",
            headers={"Retry-After": "60"},
        ),
        TransactionProcessingError: lambda request, exc: HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Transaction processing error: {str(exc)}",
        ),
    }


# Service cleanup function
def cleanup_transaction_service_instances():
    """
    Clean up transaction service instances (for application shutdown).
    """
    global _service_instances

    logger.info("Cleaning up transaction processing service instances")

    for service_name, instance in _service_instances.items():
        try:
            if hasattr(instance, "close"):
                instance.close()
            elif hasattr(instance, "cleanup"):
                instance.cleanup()
            elif hasattr(instance, "shutdown"):
                instance.shutdown()
            logger.debug(f"Cleaned up {service_name}")
        except Exception as e:
            logger.error(f"Error cleaning up {service_name}: {e}")

    _service_instances.clear()
    logger.info("Transaction processing service instances cleaned up")


# Utility Dependencies
def get_processing_environment() -> str:
    """
    Get current processing environment (development/staging/production).

    Returns:
        str: Environment name
    """
    env_config = get_environment_config()
    return env_config["environment"]


def is_debug_mode() -> bool:
    """
    Check if transaction processing is in debug mode.

    Returns:
        bool: True if debug mode is enabled
    """
    env_config = get_environment_config()
    return env_config["debug_enabled"]


def get_processing_metrics() -> Dict[str, Any]:
    """
    Get transaction processing metrics for monitoring.

    Returns:
        Dict[str, Any]: Processing metrics
    """
    try:
        config = get_processing_config()
        batch_config = get_batch_config()

        return {
            "configuration": {
                "batch_size": config["batch_size"],
                "max_workers": config["max_workers"],
                "processing_timeout": config["processing_timeout"],
                "environment": config["environment"],
            },
            "batch_settings": {
                "max_batch_size": batch_config["max_batch_size"],
                "concurrent_batches": batch_config["concurrent_batches"],
                "retry_attempts": batch_config["retry_attempts"],
            },
            "service_instances": len(_service_instances),
            "timestamp": time.time(),
        }

    except Exception as e:
        logger.error(f"Error getting processing metrics: {e}")
        return {"error": str(e), "timestamp": time.time()}
