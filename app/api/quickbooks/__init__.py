"""
QuickBooks API package for OAuth2 integration and API endpoints.

This package provides FastAPI routers and utilities for QuickBooks integration:
- OAuth2 authorization flow endpoints
- Token management and refresh
- API client dependencies
- QuickBooks-specific error handling
- Rate limiting and health checks

The package is designed to integrate seamlessly with the existing FastAPI
application structure and follows the established patterns for router
organization and dependency injection.
"""

from typing import Any, Dict

# Import dependencies and utilities
from .dependencies import (
    check_qb_connectivity,
    get_current_company_id,
    get_oauth_service,
    get_qb_config,
    get_quickbooks_client,
    get_token_manager,
    require_valid_qb_token,
    verify_token_validity,
)

# Import routers for FastAPI integration
from .oauth import router as oauth_router

# API-level configuration and constants
QUICKBOOKS_API_VERSION = "v3"
QUICKBOOKS_BASE_URL_SANDBOX = "https://sandbox-quickbooks.api.intuit.com"
QUICKBOOKS_BASE_URL_PRODUCTION = "https://quickbooks.api.intuit.com"
QUICKBOOKS_DISCOVERY_DOCUMENT_URL = (
    "https://appcenter.intuit.com/api/v1/OpenID_Connect/Discovery"
)

# OAuth2 endpoints
QUICKBOOKS_OAUTH_BASE_URL = "https://appcenter.intuit.com/connect/oauth2"
QUICKBOOKS_AUTHORIZATION_URL = f"{QUICKBOOKS_OAUTH_BASE_URL}/authorize"
QUICKBOOKS_TOKEN_URL = f"{QUICKBOOKS_OAUTH_BASE_URL}/token"
QUICKBOOKS_REVOKE_URL = f"{QUICKBOOKS_OAUTH_BASE_URL}/revoke"

# API scopes
QUICKBOOKS_SCOPES = {
    "accounting": "com.intuit.quickbooks.accounting",
    "payments": "com.intuit.quickbooks.payment",
}

# Default scope for OAuth2 flow
DEFAULT_SCOPE = QUICKBOOKS_SCOPES["accounting"]

# Rate limiting configuration
RATE_LIMIT_REQUESTS_PER_MINUTE = 100
RATE_LIMIT_BURST_ALLOWANCE = 10

# Token management constants
TOKEN_REFRESH_THRESHOLD_MINUTES = 10
ACCESS_TOKEN_TTL_SECONDS = 3600  # 1 hour
REFRESH_TOKEN_TTL_SECONDS = 8726400  # 101 days

# Redis key prefixes for token storage
REDIS_KEY_PREFIX = "quickbooks"
ACCESS_TOKEN_KEY = f"{REDIS_KEY_PREFIX}:access_token"
REFRESH_TOKEN_KEY = f"{REDIS_KEY_PREFIX}:refresh_token"
EXPIRES_AT_KEY = f"{REDIS_KEY_PREFIX}:expires_at"
COMPANY_ID_KEY = f"{REDIS_KEY_PREFIX}:company_id"
STATE_KEY_PREFIX = f"{REDIS_KEY_PREFIX}:state"
RATE_LIMIT_KEY_PREFIX = f"{REDIS_KEY_PREFIX}:rate_limit"

# Error codes and messages
QUICKBOOKS_ERROR_CODES = {
    "invalid_grant": "The authorization code is invalid or expired",
    "invalid_client": "Invalid client credentials",
    "invalid_request": "The request is missing required parameters",
    "unauthorized_client": "The client is not authorized",
    "unsupported_grant_type": "The grant type is not supported",
    "invalid_scope": "The requested scope is invalid",
    "access_denied": "The user denied the authorization request",
    "server_error": "QuickBooks server error",
    "temporarily_unavailable": "QuickBooks service is temporarily unavailable",
}

# HTTP status codes for different scenarios
HTTP_STATUS_CODES = {
    "oauth_success": 200,
    "oauth_redirect": 302,
    "oauth_error": 400,
    "unauthorized": 401,
    "forbidden": 403,
    "not_found": 404,
    "rate_limited": 429,
    "server_error": 500,
    "service_unavailable": 503,
}

# Export main router for FastAPI integration
__all__ = [
    # Routers
    "oauth_router",
    # Dependencies
    "get_quickbooks_client",
    "get_oauth_service",
    "get_token_manager",
    "require_valid_qb_token",
    "get_current_company_id",
    "get_qb_config",
    "check_qb_connectivity",
    "verify_token_validity",
    # Constants
    "QUICKBOOKS_API_VERSION",
    "QUICKBOOKS_BASE_URL_SANDBOX",
    "QUICKBOOKS_BASE_URL_PRODUCTION",
    "QUICKBOOKS_DISCOVERY_DOCUMENT_URL",
    "QUICKBOOKS_AUTHORIZATION_URL",
    "QUICKBOOKS_TOKEN_URL",
    "QUICKBOOKS_REVOKE_URL",
    "QUICKBOOKS_SCOPES",
    "DEFAULT_SCOPE",
    "RATE_LIMIT_REQUESTS_PER_MINUTE",
    "RATE_LIMIT_BURST_ALLOWANCE",
    "TOKEN_REFRESH_THRESHOLD_MINUTES",
    "ACCESS_TOKEN_TTL_SECONDS",
    "REFRESH_TOKEN_TTL_SECONDS",
    "REDIS_KEY_PREFIX",
    "ACCESS_TOKEN_KEY",
    "REFRESH_TOKEN_KEY",
    "EXPIRES_AT_KEY",
    "COMPANY_ID_KEY",
    "STATE_KEY_PREFIX",
    "RATE_LIMIT_KEY_PREFIX",
    "QUICKBOOKS_ERROR_CODES",
    "HTTP_STATUS_CODES",
]


def get_api_base_url(sandbox: bool = True) -> str:
    """
    Get the appropriate QuickBooks API base URL based on environment.

    Args:
        sandbox: Whether to use sandbox environment (default: True)

    Returns:
        str: The base URL for QuickBooks API
    """
    return QUICKBOOKS_BASE_URL_SANDBOX if sandbox else QUICKBOOKS_BASE_URL_PRODUCTION


def get_oauth_urls() -> Dict[str, str]:
    """
    Get all OAuth2 endpoint URLs for QuickBooks.

    Returns:
        Dict[str, str]: Dictionary containing OAuth2 endpoint URLs
    """
    return {
        "authorization_url": QUICKBOOKS_AUTHORIZATION_URL,
        "token_url": QUICKBOOKS_TOKEN_URL,
        "revoke_url": QUICKBOOKS_REVOKE_URL,
        "discovery_url": QUICKBOOKS_DISCOVERY_DOCUMENT_URL,
    }


def get_redis_keys() -> Dict[str, str]:
    """
    Get all Redis key patterns used for QuickBooks data storage.

    Returns:
        Dict[str, str]: Dictionary containing Redis key patterns
    """
    return {
        "access_token": ACCESS_TOKEN_KEY,
        "refresh_token": REFRESH_TOKEN_KEY,
        "expires_at": EXPIRES_AT_KEY,
        "company_id": COMPANY_ID_KEY,
        "state_prefix": STATE_KEY_PREFIX,
        "rate_limit_prefix": RATE_LIMIT_KEY_PREFIX,
    }


def get_default_config() -> Dict[str, Any]:
    """
    Get default configuration values for QuickBooks integration.

    Returns:
        Dict[str, Any]: Default configuration dictionary
    """
    return {
        "api_version": QUICKBOOKS_API_VERSION,
        "default_scope": DEFAULT_SCOPE,
        "rate_limit_rpm": RATE_LIMIT_REQUESTS_PER_MINUTE,
        "rate_limit_burst": RATE_LIMIT_BURST_ALLOWANCE,
        "token_refresh_threshold": TOKEN_REFRESH_THRESHOLD_MINUTES,
        "access_token_ttl": ACCESS_TOKEN_TTL_SECONDS,
        "refresh_token_ttl": REFRESH_TOKEN_TTL_SECONDS,
    }
