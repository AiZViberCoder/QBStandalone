"""
FastAPI dependencies for QuickBooks services and authentication.

This module provides dependency injection for QuickBooks OAuth2 services,
authentication, configuration, and health checks. It implements singleton
patterns for service instances and provides clean interfaces for API endpoints.
"""

import logging
import time
from functools import lru_cache
from typing import Annotated, Any, Dict, Optional

import redis
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from redis.exceptions import RedisError

from app.config.settings import get_quickbooks_config, settings
from app.database.connection import get_redis_client

# Configure logging
logger = logging.getLogger(__name__)

# Security scheme for optional authentication
security = HTTPBearer(auto_error=False)

# Service instance cache
_service_instances: Dict[str, Any] = {}


class QuickBooksError(Exception):
    """Base exception for QuickBooks-related errors"""

    pass


class QuickBooksAuthenticationError(QuickBooksError):
    """Exception for QuickBooks authentication errors"""

    pass


class QuickBooksConfigurationError(QuickBooksError):
    """Exception for QuickBooks configuration errors"""

    pass


class QuickBooksConnectivityError(QuickBooksError):
    """Exception for QuickBooks connectivity errors"""

    pass


class QuickBooksRateLimitError(QuickBooksError):
    """Exception for QuickBooks rate limit errors"""

    pass


# Configuration Dependencies
@lru_cache(maxsize=1)
def get_qb_config() -> Dict[str, Any]:
    """
    Get QuickBooks configuration with caching.

    Returns:
        Dict[str, Any]: QuickBooks configuration dictionary

    Raises:
        QuickBooksConfigurationError: If configuration is invalid
    """
    try:
        config = get_quickbooks_config()

        # Validate required configuration
        required_fields = ["client_id", "client_secret", "redirect_uri"]
        missing_fields = [field for field in required_fields if not config.get(field)]

        if missing_fields:
            raise QuickBooksConfigurationError(
                f"Missing required QuickBooks configuration: {', '.join(missing_fields)}"
            )

        return config
    except Exception as e:
        logger.error(f"Failed to get QuickBooks configuration: {e}")
        raise QuickBooksConfigurationError(
            f"Invalid QuickBooks configuration: {e}"
        ) from e


@lru_cache(maxsize=1)
def get_rate_limit_config() -> Dict[str, Any]:
    """
    Get rate limiting configuration with caching.

    Returns:
        Dict[str, Any]: Rate limiting configuration
    """
    return {
        "requests_per_minute": settings.quickbooks.requests_per_minute,
        "window_seconds": 60,
        "burst_allowance": 10,
        "storage_backend": "redis",
        "key_prefix": "quickbooks:rate_limit",
    }


def get_environment_config() -> Dict[str, Any]:
    """
    Get environment-specific configuration.

    Returns:
        Dict[str, Any]: Environment configuration (sandbox vs production)
    """
    config = get_qb_config()
    environment = config.get("environment", "sandbox")

    return {
        "environment": environment,
        "is_sandbox": environment == "sandbox",
        "is_production": environment == "production",
        "base_url": config.get("base_url"),
        "discovery_url": config.get("discovery_document_url"),
    }


# Service Dependencies
def get_token_manager():
    """
    Get or create QuickBooksTokenManager instance (singleton).

    Returns:
        QuickBooksTokenManager: Token manager instance

    Raises:
        QuickBooksConfigurationError: If Redis is not available
    """
    if "token_manager" not in _service_instances:
        try:
            # Import here to avoid circular imports
            from app.services.quickbooks.token_manager import QuickBooksTokenManager

            # Verify Redis connectivity
            redis_client = get_redis_client()
            redis_client.ping()

            _service_instances["token_manager"] = QuickBooksTokenManager(
                redis_client=redis_client, config=get_qb_config()
            )
            logger.info("QuickBooksTokenManager instance created")

        except Exception as e:
            logger.error(f"Failed to create QuickBooksTokenManager: {e}")
            raise QuickBooksConfigurationError(
                f"Token manager initialization failed: {e}"
            ) from e

    return _service_instances["token_manager"]


def get_oauth_service(token_manager: Annotated[Any, Depends(get_token_manager)]):
    """
    Get or create QuickBooksOAuthService instance (singleton).

    Args:
        token_manager: Token manager dependency

    Returns:
        QuickBooksOAuthService: OAuth service instance
    """
    if "oauth_service" not in _service_instances:
        try:
            # Import here to avoid circular imports
            from app.services.quickbooks.oauth_service import QuickBooksOAuthService

            _service_instances["oauth_service"] = QuickBooksOAuthService(
                config=get_qb_config(), token_manager=token_manager
            )
            logger.info("QuickBooksOAuthService instance created")

        except Exception as e:
            logger.error(f"Failed to create QuickBooksOAuthService: {e}")
            raise QuickBooksConfigurationError(
                f"OAuth service initialization failed: {e}"
            ) from e

    return _service_instances["oauth_service"]


def get_quickbooks_client(token_manager: Annotated[Any, Depends(get_token_manager)]):
    """
    Get or create QuickBooksClient instance (singleton).

    Args:
        token_manager: Token manager dependency

    Returns:
        QuickBooksClient: API client instance
    """
    if "quickbooks_client" not in _service_instances:
        try:
            # Import here to avoid circular imports
            from app.services.quickbooks.client import QuickBooksClient

            _service_instances["quickbooks_client"] = QuickBooksClient(
                config=get_qb_config(),
                token_manager=token_manager,
                rate_limit_config=get_rate_limit_config(),
            )
            logger.info("QuickBooksClient instance created")

        except Exception as e:
            logger.error(f"Failed to create QuickBooksClient: {e}")
            raise QuickBooksConfigurationError(
                f"QuickBooks client initialization failed: {e}"
            ) from e

    return _service_instances["quickbooks_client"]


# Authentication Dependencies
async def require_valid_qb_token(
    token_manager: Annotated[Any, Depends(get_token_manager)],
) -> Dict[str, Any]:
    """
    Dependency that ensures a valid QuickBooks token exists.

    Args:
        token_manager: Token manager dependency

    Returns:
        Dict[str, Any]: Token information including company_id

    Raises:
        HTTPException: If no valid token exists
    """
    try:
        # Check if tokens exist
        if not await token_manager.token_exists():
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="QuickBooks authentication required. Please complete OAuth flow.",
                headers={"WWW-Authenticate": "Bearer"},
            )

        # Check if token is expired
        if await token_manager.is_token_expired():
            # Try to refresh the token
            try:
                await token_manager.refresh_access_token()
                logger.info("QuickBooks token refreshed successfully")
            except Exception as refresh_error:
                logger.error(f"Failed to refresh QuickBooks token: {refresh_error}")
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="QuickBooks token expired and refresh failed. Please re-authenticate.",
                    headers={"WWW-Authenticate": "Bearer"},
                )

        # Get token information
        access_token = await token_manager.get_access_token()
        company_id = await token_manager.get_company_id()

        if not access_token or not company_id:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid QuickBooks token data. Please re-authenticate.",
                headers={"WWW-Authenticate": "Bearer"},
            )

        return {
            "access_token": access_token,
            "company_id": company_id,
            "token_type": "Bearer",
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Token validation error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to validate QuickBooks authentication",
        ) from e


async def get_current_company_id(
    token_info: Annotated[Dict[str, Any], Depends(require_valid_qb_token)],
) -> str:
    """
    Extract company/realm ID from validated token.

    Args:
        token_info: Token information from require_valid_qb_token

    Returns:
        str: QuickBooks company/realm ID
    """
    return token_info["company_id"]


async def optional_qb_authentication(
    credentials: Annotated[Optional[HTTPAuthorizationCredentials], Depends(security)],
    token_manager: Annotated[Any, Depends(get_token_manager)],
) -> Optional[Dict[str, Any]]:
    """
    Optional QuickBooks authentication dependency.

    This dependency allows endpoints to work with or without QuickBooks authentication.
    If credentials are provided, it validates them. If not, it returns None.

    Args:
        credentials: Optional HTTP Bearer credentials
        token_manager: Token manager dependency

    Returns:
        Optional[Dict[str, Any]]: Token information if authenticated, None otherwise
    """
    if not credentials:
        return None

    try:
        # Use the required authentication dependency
        return await require_valid_qb_token(token_manager)
    except HTTPException:
        # Return None for optional authentication instead of raising
        return None


# Health Check Dependencies
async def verify_token_validity(
    token_manager: Annotated[Any, Depends(get_token_manager)],
) -> Dict[str, Any]:
    """
    Verify QuickBooks token validity for health checks.

    Args:
        token_manager: Token manager dependency

    Returns:
        Dict[str, Any]: Token status information
    """
    try:
        token_exists = await token_manager.token_exists()

        if not token_exists:
            return {
                "status": "no_token",
                "valid": False,
                "message": "No QuickBooks token found",
                "timestamp": time.time(),
            }

        is_expired = await token_manager.is_token_expired()
        needs_refresh = await token_manager.needs_refresh()

        if is_expired:
            return {
                "status": "expired",
                "valid": False,
                "message": "QuickBooks token has expired",
                "timestamp": time.time(),
            }

        if needs_refresh:
            return {
                "status": "needs_refresh",
                "valid": True,
                "message": "QuickBooks token needs refresh soon",
                "timestamp": time.time(),
            }

        return {
            "status": "valid",
            "valid": True,
            "message": "QuickBooks token is valid",
            "timestamp": time.time(),
        }

    except Exception as e:
        logger.error(f"Token validity check failed: {e}")
        return {
            "status": "error",
            "valid": False,
            "message": f"Token validation error: {str(e)}",
            "timestamp": time.time(),
        }


async def check_qb_connectivity(
    client: Annotated[Any, Depends(get_quickbooks_client)],
) -> Dict[str, Any]:
    """
    Check QuickBooks API connectivity for health checks.

    Args:
        client: QuickBooks client dependency

    Returns:
        Dict[str, Any]: Connectivity status information
    """
    try:
        # Perform a lightweight connectivity check
        # This would typically be a minimal API call like getting company info
        connectivity_result = await client.check_connectivity()

        return {
            "status": "connected",
            "api_reachable": True,
            "response_time_ms": connectivity_result.get("response_time_ms", 0),
            "message": "QuickBooks API is reachable",
            "timestamp": time.time(),
        }

    except QuickBooksAuthenticationError as e:
        return {
            "status": "auth_error",
            "api_reachable": True,
            "message": f"QuickBooks authentication error: {str(e)}",
            "timestamp": time.time(),
        }

    except QuickBooksRateLimitError as e:
        return {
            "status": "rate_limited",
            "api_reachable": True,
            "message": f"QuickBooks rate limit exceeded: {str(e)}",
            "timestamp": time.time(),
        }

    except QuickBooksConnectivityError as e:
        return {
            "status": "unreachable",
            "api_reachable": False,
            "message": f"QuickBooks API unreachable: {str(e)}",
            "timestamp": time.time(),
        }

    except Exception as e:
        logger.error(f"QuickBooks connectivity check failed: {e}")
        return {
            "status": "error",
            "api_reachable": False,
            "message": f"Connectivity check error: {str(e)}",
            "timestamp": time.time(),
        }


# Rate Limiting Dependencies
async def check_rate_limit(
    redis_client: Annotated[redis.Redis, Depends(get_redis_client)],
) -> Dict[str, Any]:
    """
    Check current rate limit status.

    Args:
        redis_client: Redis client dependency

    Returns:
        Dict[str, Any]: Rate limit status information
    """
    try:
        rate_config = get_rate_limit_config()
        current_minute = int(time.time() // 60)
        rate_key = f"{rate_config['key_prefix']}:{current_minute}"

        current_count = redis_client.get(rate_key)
        current_count = int(current_count) if current_count else 0

        limit = rate_config["requests_per_minute"]
        remaining = max(0, limit - current_count)

        return {
            "limit": limit,
            "used": current_count,
            "remaining": remaining,
            "reset_time": (current_minute + 1) * 60,
            "window_seconds": rate_config["window_seconds"],
            "status": "ok" if remaining > 0 else "exceeded",
        }

    except RedisError as e:
        logger.error(f"Rate limit check failed: {e}")
        return {"status": "error", "message": f"Rate limit check error: {str(e)}"}


# Utility Dependencies
def get_qb_environment() -> str:
    """
    Get current QuickBooks environment (sandbox/production).

    Returns:
        str: Environment name
    """
    env_config = get_environment_config()
    return env_config["environment"]


def is_qb_sandbox() -> bool:
    """
    Check if QuickBooks is configured for sandbox environment.

    Returns:
        bool: True if sandbox, False if production
    """
    env_config = get_environment_config()
    return env_config["is_sandbox"]


# Service cleanup function
def cleanup_service_instances():
    """
    Clean up service instances (for application shutdown).
    """
    global _service_instances

    logger.info("Cleaning up QuickBooks service instances")

    for service_name, instance in _service_instances.items():
        try:
            if hasattr(instance, "close"):
                instance.close()
            elif hasattr(instance, "cleanup"):
                instance.cleanup()
            logger.debug(f"Cleaned up {service_name}")
        except Exception as e:
            logger.error(f"Error cleaning up {service_name}: {e}")

    _service_instances.clear()
    logger.info("QuickBooks service instances cleaned up")


# Exception handlers for FastAPI
def create_qb_exception_handlers():
    """
    Create exception handlers for QuickBooks-specific errors.

    Returns:
        Dict: Exception handlers for FastAPI
    """
    return {
        QuickBooksAuthenticationError: lambda request, exc: HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(exc),
            headers={"WWW-Authenticate": "Bearer"},
        ),
        QuickBooksConfigurationError: lambda request, exc: HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"QuickBooks configuration error: {str(exc)}",
        ),
        QuickBooksConnectivityError: lambda request, exc: HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"QuickBooks service unavailable: {str(exc)}",
        ),
        QuickBooksRateLimitError: lambda request, exc: HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"QuickBooks rate limit exceeded: {str(exc)}",
            headers={"Retry-After": "60"},
        ),
        QuickBooksError: lambda request, exc: HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"QuickBooks error: {str(exc)}",
        ),
    }
