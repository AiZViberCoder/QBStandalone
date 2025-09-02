"""
QuickBooks Services Package

This package provides comprehensive QuickBooks OAuth2 integration and API client functionality.
It includes OAuth flow management, token storage and refresh, rate-limited API communication,
and type-safe data models for QuickBooks operations.

The package is designed to work with the existing Redis infrastructure and configuration
system, providing a clean interface for the API layer to interact with QuickBooks services.
"""

from typing import TYPE_CHECKING

from .client import QuickBooksClient

# Import all service classes for easy access
from .oauth_service import QuickBooksOAuthService
from .token_manager import QuickBooksTokenManager
from .types import (
    AuthorizationRequest,
    CompanyInfo,
    OAuthConfig,
    OAuthScope,
    QuickBooksAPIResponse,
    QuickBooksEnvironment,
    QuickBooksError,
    QuickBooksToken,
    RateLimitConfig,
    TokenRefreshRequest,
    TokenResponse,
)

# QuickBooks API constants
QUICKBOOKS_API_VERSION = "v3"
QUICKBOOKS_SANDBOX_BASE_URL = "https://sandbox-quickbooks.api.intuit.com"
QUICKBOOKS_PRODUCTION_BASE_URL = "https://quickbooks.api.intuit.com"

# OAuth2 endpoints
QUICKBOOKS_OAUTH_BASE_URL = "https://appcenter.intuit.com/connect/oauth2"
QUICKBOOKS_DISCOVERY_SANDBOX_URL = "https://appcenter.intuit.com/api/v1/OpenID_sandbox"
QUICKBOOKS_DISCOVERY_PRODUCTION_URL = (
    "https://appcenter.intuit.com/api/v1/OpenID_production"
)

# Token storage keys for Redis
REDIS_ACCESS_TOKEN_KEY = "quickbooks:access_token"
REDIS_REFRESH_TOKEN_KEY = "quickbooks:refresh_token"
REDIS_TOKEN_EXPIRES_AT_KEY = "quickbooks:expires_at"
REDIS_COMPANY_ID_KEY = "quickbooks:company_id"
REDIS_OAUTH_STATE_KEY = "quickbooks:oauth_state:{state}"
REDIS_RATE_LIMIT_KEY = "quickbooks:rate_limit:{window}"

# Rate limiting constants
DEFAULT_RATE_LIMIT_PER_MINUTE = 100
DEFAULT_RATE_LIMIT_BURST = 10
DEFAULT_RATE_LIMIT_WINDOW = 60

# Token management constants
DEFAULT_ACCESS_TOKEN_TTL = 3600  # 1 hour
DEFAULT_REFRESH_TOKEN_TTL = 8726400  # 101 days
DEFAULT_REFRESH_THRESHOLD_MINUTES = 10
DEFAULT_STATE_TTL = 600  # 10 minutes

# API request constants
DEFAULT_REQUEST_TIMEOUT = 30
DEFAULT_MAX_RETRY_ATTEMPTS = 3
DEFAULT_RETRY_DELAY = 5

# Export all public classes and constants
__all__ = [
    # Service classes
    "QuickBooksOAuthService",
    "QuickBooksTokenManager",
    "QuickBooksClient",
    # Type definitions
    "QuickBooksToken",
    "TokenResponse",
    "AuthorizationRequest",
    "TokenRefreshRequest",
    "QuickBooksAPIResponse",
    "QuickBooksError",
    "CompanyInfo",
    "OAuthConfig",
    "RateLimitConfig",
    "OAuthScope",
    "QuickBooksEnvironment",
    # API constants
    "QUICKBOOKS_API_VERSION",
    "QUICKBOOKS_SANDBOX_BASE_URL",
    "QUICKBOOKS_PRODUCTION_BASE_URL",
    # OAuth2 constants
    "QUICKBOOKS_OAUTH_BASE_URL",
    "QUICKBOOKS_DISCOVERY_SANDBOX_URL",
    "QUICKBOOKS_DISCOVERY_PRODUCTION_URL",
    # Redis keys
    "REDIS_ACCESS_TOKEN_KEY",
    "REDIS_REFRESH_TOKEN_KEY",
    "REDIS_TOKEN_EXPIRES_AT_KEY",
    "REDIS_COMPANY_ID_KEY",
    "REDIS_OAUTH_STATE_KEY",
    "REDIS_RATE_LIMIT_KEY",
    # Rate limiting constants
    "DEFAULT_RATE_LIMIT_PER_MINUTE",
    "DEFAULT_RATE_LIMIT_BURST",
    "DEFAULT_RATE_LIMIT_WINDOW",
    # Token constants
    "DEFAULT_ACCESS_TOKEN_TTL",
    "DEFAULT_REFRESH_TOKEN_TTL",
    "DEFAULT_REFRESH_THRESHOLD_MINUTES",
    "DEFAULT_STATE_TTL",
    # Request constants
    "DEFAULT_REQUEST_TIMEOUT",
    "DEFAULT_MAX_RETRY_ATTEMPTS",
    "DEFAULT_RETRY_DELAY",
]

# Type alias for convenience
if TYPE_CHECKING:
    QuickBooksTypes = type(
        "QuickBooksTypes",
        (),
        {
            "Token": QuickBooksToken,
            "TokenResponse": TokenResponse,
            "AuthorizationRequest": AuthorizationRequest,
            "TokenRefreshRequest": TokenRefreshRequest,
            "APIResponse": QuickBooksAPIResponse,
            "Error": QuickBooksError,
            "CompanyInfo": CompanyInfo,
            "OAuthConfig": OAuthConfig,
            "RateLimitConfig": RateLimitConfig,
            "Scope": OAuthScope,
            "Environment": QuickBooksEnvironment,
        },
    )
else:
    # Runtime type collection for easier access
    class QuickBooksTypes:
        """Collection of QuickBooks type definitions for easier access"""

        Token = QuickBooksToken
        TokenResponse = TokenResponse
        AuthorizationRequest = AuthorizationRequest
        TokenRefreshRequest = TokenRefreshRequest
        APIResponse = QuickBooksAPIResponse
        Error = QuickBooksError
        CompanyInfo = CompanyInfo
        OAuthConfig = OAuthConfig
        RateLimitConfig = RateLimitConfig
        Scope = OAuthScope
        Environment = QuickBooksEnvironment


# Add QuickBooksTypes to exports
__all__.append("QuickBooksTypes")


def get_api_base_url(environment: str = "sandbox") -> str:
    """
    Get the appropriate QuickBooks API base URL for the given environment.

    Args:
        environment: Either 'sandbox' or 'production'

    Returns:
        The base URL for the QuickBooks API

    Raises:
        ValueError: If environment is not 'sandbox' or 'production'
    """
    if environment == "sandbox":
        return QUICKBOOKS_SANDBOX_BASE_URL
    elif environment == "production":
        return QUICKBOOKS_PRODUCTION_BASE_URL
    else:
        raise ValueError(
            f"Invalid environment: {environment}. Must be 'sandbox' or 'production'"
        )


def get_discovery_url(environment: str = "sandbox") -> str:
    """
    Get the appropriate QuickBooks OAuth discovery document URL for the given environment.

    Args:
        environment: Either 'sandbox' or 'production'

    Returns:
        The discovery document URL for the QuickBooks OAuth service

    Raises:
        ValueError: If environment is not 'sandbox' or 'production'
    """
    if environment == "sandbox":
        return QUICKBOOKS_DISCOVERY_SANDBOX_URL
    elif environment == "production":
        return QUICKBOOKS_DISCOVERY_PRODUCTION_URL
    else:
        raise ValueError(
            f"Invalid environment: {environment}. Must be 'sandbox' or 'production'"
        )


def get_redis_key(key_template: str, **kwargs) -> str:
    """
    Format a Redis key template with the provided parameters.

    Args:
        key_template: The Redis key template (e.g., REDIS_OAUTH_STATE_KEY)
        **kwargs: Parameters to format into the template

    Returns:
        The formatted Redis key

    Example:
        >>> get_redis_key(REDIS_OAUTH_STATE_KEY, state="abc123")
        'quickbooks:oauth_state:abc123'
    """
    return key_template.format(**kwargs)


# Add utility functions to exports
__all__.extend(
    [
        "get_api_base_url",
        "get_discovery_url",
        "get_redis_key",
    ]
)
