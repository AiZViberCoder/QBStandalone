"""
QuickBooks API client with rate limiting and automatic token management.

This module implements a comprehensive HTTP client for QuickBooks API interactions
with built-in rate limiting, automatic token management, and error handling.
"""

import asyncio
import json
import logging
import time
from datetime import datetime
from typing import Any, Dict, Optional
from urllib.parse import urljoin

import httpx
from tenacity import (
    before_sleep_log,
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

from app.config.settings import settings
from app.database.connection import get_redis_client

logger = logging.getLogger(__name__)


class QuickBooksAPIError(Exception):
    """Base exception for QuickBooks API errors"""

    def __init__(
        self,
        message: str,
        status_code: Optional[int] = None,
        error_code: Optional[str] = None,
    ):
        self.message = message
        self.status_code = status_code
        self.error_code = error_code
        super().__init__(message)


class QuickBooksAuthenticationError(QuickBooksAPIError):
    """Exception for authentication/authorization errors"""

    pass


class QuickBooksRateLimitError(QuickBooksAPIError):
    """Exception for rate limit exceeded errors"""

    def __init__(self, message: str, retry_after: Optional[int] = None):
        super().__init__(message, status_code=429)
        self.retry_after = retry_after


class QuickBooksValidationError(QuickBooksAPIError):
    """Exception for validation errors"""

    pass


class QuickBooksConnectionError(QuickBooksAPIError):
    """Exception for connection errors"""

    pass


class RateLimiter:
    """Redis-based sliding window rate limiter for QuickBooks API"""

    def __init__(
        self, redis_client, requests_per_minute: int = 100, window_seconds: int = 60
    ):
        self.redis_client = redis_client
        self.requests_per_minute = requests_per_minute
        self.window_seconds = window_seconds
        self.window_ms = window_seconds * 1000

        # Lua script for atomic rate limiting
        self.rate_limit_script = """
        local key = KEYS[1]
        local now = tonumber(ARGV[1])
        local window = tonumber(ARGV[2])
        local limit = tonumber(ARGV[3])
        
        -- Remove entries outside the window
        redis.call('ZREMRANGEBYSCORE', key, 0, now - window)
        
        -- Get current count
        local count = redis.call('ZCARD', key)
        
        if count < limit then
            -- Add the new request
            redis.call('ZADD', key, now, now)
            -- Set expiry to window size plus buffer
            redis.call('PEXPIRE', key, window + 10000)
            return {1, count + 1}  -- Allowed, new count
        else
            return {0, count}  -- Rate limit exceeded, current count
        end
        """

        # Register the script
        self.script_sha = self.redis_client.script_load(self.rate_limit_script)

    async def is_allowed(self, identifier: str = "default") -> tuple[bool, int]:
        """
        Check if request is allowed under rate limit.

        Args:
            identifier: Unique identifier for rate limiting (e.g., company_id)

        Returns:
            Tuple of (is_allowed, current_count)
        """
        try:
            key = f"quickbooks:rate_limit:{identifier}"
            now = int(time.time() * 1000)  # Current time in milliseconds

            result = self.redis_client.evalsha(
                self.script_sha,
                1,  # Number of keys
                key,
                now,
                self.window_ms,
                self.requests_per_minute,
            )

            is_allowed = bool(result[0])
            current_count = int(result[1])

            if not is_allowed:
                logger.warning(
                    f"Rate limit exceeded for {identifier}. "
                    f"Current count: {current_count}/{self.requests_per_minute}"
                )

            return is_allowed, current_count

        except Exception as e:
            logger.error(f"Rate limiter error: {e}")
            # Fail open - allow request if rate limiter fails
            return True, 0

    async def wait_for_reset(self, identifier: str = "default") -> int:
        """
        Calculate seconds to wait until rate limit resets.

        Args:
            identifier: Unique identifier for rate limiting

        Returns:
            Seconds to wait
        """
        try:
            key = f"quickbooks:rate_limit:{identifier}"
            now = int(time.time() * 1000)

            # Get the oldest entry in the window
            oldest_entries = self.redis_client.zrange(key, 0, 0, withscores=True)

            if not oldest_entries:
                return 0

            oldest_timestamp = int(oldest_entries[0][1])
            reset_time = oldest_timestamp + self.window_ms
            wait_time = max(0, (reset_time - now) / 1000)

            return int(wait_time) + 1  # Add 1 second buffer

        except Exception as e:
            logger.error(f"Error calculating rate limit reset time: {e}")
            return 60  # Default wait time


class QuickBooksClient:
    """
    Rate-limited QuickBooks API client with automatic token management.

    This client provides a comprehensive interface for QuickBooks API interactions
    with built-in rate limiting, automatic token refresh, and error handling.
    """

    def __init__(self, token_manager=None, company_id: Optional[str] = None):
        """
        Initialize QuickBooks client.

        Args:
            token_manager: Token manager instance for authentication
            company_id: QuickBooks company/realm ID
        """
        self.token_manager = token_manager
        self.company_id = company_id
        self.config = settings.get_quickbooks_config()

        # Initialize Redis client and rate limiter
        self.redis_client = get_redis_client()
        self.rate_limiter = RateLimiter(
            self.redis_client,
            requests_per_minute=self.config["requests_per_minute"],
            window_seconds=self.config["rate_limit_window"],
        )

        # HTTP client configuration
        self.timeout = httpx.Timeout(
            timeout=self.config["request_timeout"],
            connect=10.0,
            read=self.config["request_timeout"],
            write=10.0,
            pool=5.0,
        )

        # Initialize async HTTP client
        self._client: Optional[httpx.AsyncClient] = None

        # API endpoints
        self.base_url = self.config["base_url"]
        self.api_version = "v3"

        # Request tracking for metrics
        self.request_count = 0
        self.error_count = 0
        self.last_request_time: Optional[datetime] = None

    async def __aenter__(self):
        """Async context manager entry"""
        await self._ensure_client()
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Async context manager exit"""
        await self.close()

    async def _ensure_client(self):
        """Ensure HTTP client is initialized"""
        if self._client is None:
            self._client = httpx.AsyncClient(
                timeout=self.timeout,
                limits=httpx.Limits(
                    max_keepalive_connections=10,
                    max_connections=20,
                    keepalive_expiry=30.0,
                ),
                headers={
                    "Accept": "application/json",
                    "Content-Type": "application/json",
                    "User-Agent": f"UFlow-Invoicing/{settings.app.app_version}",
                },
            )

    async def close(self):
        """Close HTTP client"""
        if self._client:
            await self._client.aclose()
            self._client = None

    def _build_url(self, endpoint: str) -> str:
        """
        Build full API URL for endpoint.

        Args:
            endpoint: API endpoint path

        Returns:
            Full API URL
        """
        if not self.company_id:
            raise QuickBooksAPIError("Company ID is required for API requests")

        # Remove leading slash if present
        endpoint = endpoint.lstrip("/")

        # Build URL: base_url/v3/company/{company_id}/endpoint
        url = urljoin(
            self.base_url, f"{self.api_version}/company/{self.company_id}/{endpoint}"
        )

        return url

    async def _get_auth_headers(self) -> Dict[str, str]:
        """
        Get authentication headers with valid access token.

        Returns:
            Dictionary with Authorization header

        Raises:
            QuickBooksAuthenticationError: If token is invalid or refresh fails
        """
        if not self.token_manager:
            raise QuickBooksAuthenticationError("Token manager not configured")

        try:
            # Check if token needs refresh
            if self.token_manager.needs_refresh():
                logger.info("Token needs refresh, attempting automatic refresh")
                await self.token_manager.refresh_access_token()

            # Get current access token
            access_token = await self.token_manager.get_access_token()

            if not access_token:
                raise QuickBooksAuthenticationError("No valid access token available")

            return {"Authorization": f"Bearer {access_token}"}

        except Exception as e:
            logger.error(f"Failed to get authentication headers: {e}")
            raise QuickBooksAuthenticationError(f"Authentication failed: {e}")

    async def _check_rate_limit(self) -> None:
        """
        Check and enforce rate limiting.

        Raises:
            QuickBooksRateLimitError: If rate limit is exceeded
        """
        identifier = self.company_id or "default"
        is_allowed, current_count = await self.rate_limiter.is_allowed(identifier)

        if not is_allowed:
            wait_time = await self.rate_limiter.wait_for_reset(identifier)
            raise QuickBooksRateLimitError(
                f"Rate limit exceeded. Current: {current_count}/{self.config['requests_per_minute']}. "
                f"Retry after {wait_time} seconds.",
                retry_after=wait_time,
            )

        logger.debug(
            f"Rate limit check passed: {current_count}/{self.config['requests_per_minute']}"
        )

    def _handle_response_errors(self, response: httpx.Response) -> None:
        """
        Handle HTTP response errors and convert to appropriate exceptions.

        Args:
            response: HTTP response object

        Raises:
            QuickBooksAPIError: For various API errors
        """
        if response.status_code == 200:
            return

        try:
            error_data = response.json()
        except (json.JSONDecodeError, ValueError):
            error_data = {"message": response.text}

        error_message = error_data.get("message", f"HTTP {response.status_code}")
        error_code = error_data.get("code", str(response.status_code))

        # Log the error for debugging
        logger.error(
            f"QuickBooks API error: {response.status_code} - {error_message}. "
            f"URL: {response.url}, Response: {response.text[:500]}"
        )

        # Map status codes to specific exceptions
        if response.status_code == 401:
            raise QuickBooksAuthenticationError(
                f"Authentication failed: {error_message}",
                status_code=response.status_code,
                error_code=error_code,
            )
        elif response.status_code == 403:
            raise QuickBooksAuthenticationError(
                f"Access forbidden: {error_message}",
                status_code=response.status_code,
                error_code=error_code,
            )
        elif response.status_code == 429:
            retry_after = int(response.headers.get("Retry-After", 60))
            raise QuickBooksRateLimitError(
                f"Rate limit exceeded: {error_message}", retry_after=retry_after
            )
        elif response.status_code == 400:
            raise QuickBooksValidationError(
                f"Validation error: {error_message}",
                status_code=response.status_code,
                error_code=error_code,
            )
        elif response.status_code >= 500:
            raise QuickBooksAPIError(
                f"Server error: {error_message}",
                status_code=response.status_code,
                error_code=error_code,
            )
        else:
            raise QuickBooksAPIError(
                f"API error: {error_message}",
                status_code=response.status_code,
                error_code=error_code,
            )

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=1, max=10),
        retry=retry_if_exception_type(
            (
                QuickBooksConnectionError,
                QuickBooksRateLimitError,
                httpx.TimeoutException,
                httpx.ConnectError,
            )
        ),
        before_sleep=before_sleep_log(logger, logging.WARNING),
    )
    async def _make_request(
        self,
        method: str,
        endpoint: str,
        params: Optional[Dict[str, Any]] = None,
        json_data: Optional[Dict[str, Any]] = None,
        headers: Optional[Dict[str, str]] = None,
    ) -> Dict[str, Any]:
        """
        Make HTTP request to QuickBooks API with retries and error handling.

        Args:
            method: HTTP method (GET, POST, PUT, DELETE)
            endpoint: API endpoint
            params: Query parameters
            json_data: JSON request body
            headers: Additional headers

        Returns:
            Response data as dictionary

        Raises:
            QuickBooksAPIError: For various API errors
        """
        await self._ensure_client()

        # Check rate limiting
        await self._check_rate_limit()

        # Build URL
        url = self._build_url(endpoint)

        # Prepare headers
        request_headers = await self._get_auth_headers()
        if headers:
            request_headers.update(headers)

        # Update metrics
        self.request_count += 1
        self.last_request_time = datetime.utcnow()

        try:
            logger.debug(f"Making {method} request to {url}")

            response = await self._client.request(
                method=method,
                url=url,
                params=params,
                json=json_data,
                headers=request_headers,
            )

            # Handle response errors
            self._handle_response_errors(response)

            # Parse response
            try:
                response_data = response.json()
                logger.debug(f"Request successful: {method} {url}")
                return response_data
            except (json.JSONDecodeError, ValueError) as e:
                logger.error(f"Failed to parse JSON response: {e}")
                raise QuickBooksAPIError(f"Invalid JSON response: {e}")

        except httpx.TimeoutException as e:
            logger.error(f"Request timeout: {e}")
            self.error_count += 1
            raise QuickBooksConnectionError(f"Request timeout: {e}")

        except httpx.ConnectError as e:
            logger.error(f"Connection error: {e}")
            self.error_count += 1
            raise QuickBooksConnectionError(f"Connection error: {e}")

        except QuickBooksAuthenticationError as e:
            # Try to refresh token and retry once
            if self.token_manager and "401" in str(e.status_code):
                logger.info("Attempting token refresh after 401 error")
                try:
                    await self.token_manager.refresh_access_token()
                    # Update headers with new token
                    request_headers = await self._get_auth_headers()

                    # Retry the request
                    response = await self._client.request(
                        method=method,
                        url=url,
                        params=params,
                        json=json_data,
                        headers=request_headers,
                    )

                    self._handle_response_errors(response)
                    return response.json()

                except Exception as refresh_error:
                    logger.error(f"Token refresh failed: {refresh_error}")
                    self.error_count += 1
                    raise

            self.error_count += 1
            raise

        except QuickBooksRateLimitError as e:
            logger.warning(f"Rate limit exceeded, waiting {e.retry_after} seconds")
            if e.retry_after:
                await asyncio.sleep(e.retry_after)
            self.error_count += 1
            raise

        except Exception as e:
            logger.error(f"Unexpected error in API request: {e}")
            self.error_count += 1
            raise QuickBooksAPIError(f"Unexpected error: {e}") from e

    # HTTP method wrappers

    async def get(
        self,
        endpoint: str,
        params: Optional[Dict[str, Any]] = None,
        headers: Optional[Dict[str, str]] = None,
    ) -> Dict[str, Any]:
        """
        Make GET request to QuickBooks API.

        Args:
            endpoint: API endpoint
            params: Query parameters
            headers: Additional headers

        Returns:
            Response data
        """
        return await self._make_request("GET", endpoint, params=params, headers=headers)

    async def post(
        self,
        endpoint: str,
        json_data: Optional[Dict[str, Any]] = None,
        params: Optional[Dict[str, Any]] = None,
        headers: Optional[Dict[str, str]] = None,
    ) -> Dict[str, Any]:
        """
        Make POST request to QuickBooks API.

        Args:
            endpoint: API endpoint
            json_data: JSON request body
            params: Query parameters
            headers: Additional headers

        Returns:
            Response data
        """
        return await self._make_request(
            "POST", endpoint, params=params, json_data=json_data, headers=headers
        )

    async def put(
        self,
        endpoint: str,
        json_data: Optional[Dict[str, Any]] = None,
        params: Optional[Dict[str, Any]] = None,
        headers: Optional[Dict[str, str]] = None,
    ) -> Dict[str, Any]:
        """
        Make PUT request to QuickBooks API.

        Args:
            endpoint: API endpoint
            json_data: JSON request body
            params: Query parameters
            headers: Additional headers

        Returns:
            Response data
        """
        return await self._make_request(
            "PUT", endpoint, params=params, json_data=json_data, headers=headers
        )

    async def delete(
        self,
        endpoint: str,
        params: Optional[Dict[str, Any]] = None,
        headers: Optional[Dict[str, str]] = None,
    ) -> Dict[str, Any]:
        """
        Make DELETE request to QuickBooks API.

        Args:
            endpoint: API endpoint
            params: Query parameters
            headers: Additional headers

        Returns:
            Response data
        """
        return await self._make_request(
            "DELETE", endpoint, params=params, headers=headers
        )

    # QuickBooks-specific API methods

    async def get_company_info(self) -> Dict[str, Any]:
        """
        Get company information.

        Returns:
            Company information data
        """
        return await self.get("companyinfo/1")

    async def query(self, entity: str, query_string: str = None) -> Dict[str, Any]:
        """
        Execute QuickBooks query.

        Args:
            entity: Entity type (e.g., 'customer', 'item', 'invoice')
            query_string: SQL-like query string

        Returns:
            Query results
        """
        params = {}
        if query_string:
            params["query"] = query_string
        else:
            params["query"] = f"SELECT * FROM {entity}"

        return await self.get("query", params=params)

    async def get_entity(self, entity_type: str, entity_id: str) -> Dict[str, Any]:
        """
        Get specific entity by ID.

        Args:
            entity_type: Type of entity (e.g., 'customer', 'item')
            entity_id: Entity ID

        Returns:
            Entity data
        """
        return await self.get(f"{entity_type}/{entity_id}")

    async def create_entity(
        self, entity_type: str, entity_data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Create new entity.

        Args:
            entity_type: Type of entity to create
            entity_data: Entity data

        Returns:
            Created entity data
        """
        return await self.post(entity_type, json_data=entity_data)

    async def update_entity(
        self, entity_type: str, entity_data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Update existing entity.

        Args:
            entity_type: Type of entity to update
            entity_data: Updated entity data (must include Id and SyncToken)

        Returns:
            Updated entity data
        """
        return await self.post(entity_type, json_data=entity_data)

    async def delete_entity(
        self, entity_type: str, entity_id: str, sync_token: str
    ) -> Dict[str, Any]:
        """
        Delete entity (soft delete).

        Args:
            entity_type: Type of entity to delete
            entity_id: Entity ID
            sync_token: Current sync token

        Returns:
            Deleted entity data
        """
        delete_data = {"Id": entity_id, "SyncToken": sync_token}

        params = {"operation": "delete"}
        return await self.post(entity_type, json_data=delete_data, params=params)

    # Health check and metrics methods

    async def health_check(self) -> Dict[str, Any]:
        """
        Perform health check by testing API connectivity.

        Returns:
            Health check results
        """
        try:
            start_time = time.time()
            await self.get_company_info()
            response_time = time.time() - start_time

            return {
                "status": "healthy",
                "response_time": response_time,
                "company_id": self.company_id,
                "api_accessible": True,
                "last_request": self.last_request_time.isoformat()
                if self.last_request_time
                else None,
            }

        except Exception as e:
            return {
                "status": "unhealthy",
                "error": str(e),
                "company_id": self.company_id,
                "api_accessible": False,
                "last_request": self.last_request_time.isoformat()
                if self.last_request_time
                else None,
            }

    def get_metrics(self) -> Dict[str, Any]:
        """
        Get client metrics.

        Returns:
            Client metrics data
        """
        return {
            "request_count": self.request_count,
            "error_count": self.error_count,
            "error_rate": self.error_count / max(self.request_count, 1),
            "last_request_time": self.last_request_time.isoformat()
            if self.last_request_time
            else None,
            "company_id": self.company_id,
            "rate_limit_config": {
                "requests_per_minute": self.config["requests_per_minute"],
                "window_seconds": self.config["rate_limit_window"],
            },
        }


# Factory function for dependency injection
async def create_quickbooks_client(
    token_manager=None, company_id: Optional[str] = None
) -> QuickBooksClient:
    """
    Factory function to create QuickBooks client instance.

    Args:
        token_manager: Token manager instance
        company_id: QuickBooks company/realm ID

    Returns:
        Configured QuickBooks client
    """
    client = QuickBooksClient(token_manager=token_manager, company_id=company_id)
    await client._ensure_client()
    return client


# Utility functions for common operations
async def test_quickbooks_connectivity(client: QuickBooksClient) -> bool:
    """
    Test QuickBooks API connectivity.

    Args:
        client: QuickBooks client instance

    Returns:
        True if connection is successful
    """
    try:
        await client.get_company_info()
        return True
    except Exception as e:
        logger.error(f"QuickBooks connectivity test failed: {e}")
        return False


async def get_rate_limit_status(client: QuickBooksClient) -> Dict[str, Any]:
    """
    Get current rate limit status.

    Args:
        client: QuickBooks client instance

    Returns:
        Rate limit status information
    """
    identifier = client.company_id or "default"
    is_allowed, current_count = await client.rate_limiter.is_allowed(identifier)

    if not is_allowed:
        wait_time = await client.rate_limiter.wait_for_reset(identifier)
    else:
        wait_time = 0

    return {
        "is_allowed": is_allowed,
        "current_count": current_count,
        "limit": client.config["requests_per_minute"],
        "window_seconds": client.config["rate_limit_window"],
        "wait_time": wait_time,
        "identifier": identifier,
    }
