"""
QuickBooks OAuth2 authorization flow service.

This module implements the complete OAuth2 flow for QuickBooks integration,
including authorization URL generation, token exchange, and token revocation.
It integrates with the existing Redis-based token storage and configuration system.
"""

import json
import logging
import secrets
import time
from typing import Any, Dict, Optional, Tuple
from urllib.parse import parse_qs, urlencode, urlparse

import httpx
from tenacity import (
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

from app.config.settings import settings
from app.database.connection import get_redis_client

# Configure logging
logger = logging.getLogger(__name__)

# QuickBooks OAuth2 endpoints
QUICKBOOKS_AUTHORIZATION_URL = "https://appcenter.intuit.com/connect/oauth2"
QUICKBOOKS_TOKEN_URL = "https://oauth.platform.intuit.com/oauth2/v1/tokens/bearer"
QUICKBOOKS_REVOKE_URL = "https://developer.api.intuit.com/v2/oauth2/tokens/revoke"

# Redis keys for OAuth state management
OAUTH_STATE_KEY_PREFIX = "quickbooks:oauth:state:"
TOKEN_STORAGE_PREFIX = "quickbooks:token:"


class QuickBooksOAuthError(Exception):
    """Base exception for QuickBooks OAuth errors"""

    pass


class InvalidStateError(QuickBooksOAuthError):
    """Raised when OAuth state parameter validation fails"""

    pass


class TokenExchangeError(QuickBooksOAuthError):
    """Raised when token exchange fails"""

    pass


class TokenRevocationError(QuickBooksOAuthError):
    """Raised when token revocation fails"""

    pass


class QuickBooksOAuthService:
    """
    QuickBooks OAuth2 authorization flow service.

    Handles the complete OAuth2 flow including:
    - Authorization URL generation with CSRF protection
    - Token exchange from authorization code
    - Token revocation
    - Integration with Redis for state management
    """

    def __init__(self):
        """Initialize the OAuth service with configuration from settings"""
        self.config = settings.get_quickbooks_config()
        self.redis_client = get_redis_client()

        # HTTP client for OAuth requests
        self.http_client = httpx.AsyncClient(
            timeout=httpx.Timeout(self.config["request_timeout"]),
            headers={
                "Accept": "application/json",
                "Content-Type": "application/x-www-form-urlencoded",
                "User-Agent": f"UFlow-Invoicing/{settings.app.app_version}",
            },
        )

        logger.info("QuickBooks OAuth service initialized")

    async def __aenter__(self):
        """Async context manager entry"""
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Async context manager exit"""
        await self.http_client.aclose()

    def _generate_state(self) -> str:
        """
        Generate a secure random state parameter for CSRF protection.

        Returns:
            str: A cryptographically secure random string
        """
        return secrets.token_urlsafe(32)

    def _store_state(self, state: str) -> bool:
        """
        Store OAuth state parameter in Redis with TTL.

        Args:
            state: The state parameter to store

        Returns:
            bool: True if stored successfully, False otherwise
        """
        try:
            key = f"{OAUTH_STATE_KEY_PREFIX}{state}"
            ttl = self.config["state_ttl"]

            success = self.redis_client.set(
                key, json.dumps({"created_at": time.time(), "state": state}), ex=ttl
            )

            if success:
                logger.debug(f"OAuth state stored: {state[:8]}...")
            else:
                logger.error(f"Failed to store OAuth state: {state[:8]}...")

            return bool(success)

        except Exception as e:
            logger.error(f"Error storing OAuth state: {e}")
            return False

    def _validate_and_consume_state(self, state: str) -> bool:
        """
        Validate OAuth state parameter and remove it from Redis.

        Args:
            state: The state parameter to validate

        Returns:
            bool: True if state is valid, False otherwise

        Raises:
            InvalidStateError: If state validation fails
        """
        try:
            key = f"{OAUTH_STATE_KEY_PREFIX}{state}"

            # Get and delete the state in one operation
            stored_data = self.redis_client.get(key)
            if not stored_data:
                logger.warning(f"OAuth state not found or expired: {state[:8]}...")
                raise InvalidStateError("Invalid or expired state parameter")

            # Delete the state to prevent reuse
            self.redis_client.delete(key)

            # Parse stored data
            try:
                state_info = json.loads(stored_data)
                stored_state = state_info.get("state")
                created_at = state_info.get("created_at", 0)

                if stored_state != state:
                    logger.warning(
                        f"OAuth state mismatch: expected {stored_state[:8]}..., got {state[:8]}..."
                    )
                    raise InvalidStateError("State parameter mismatch")

                # Check if state is not too old (additional safety check)
                age = time.time() - created_at
                if age > self.config["state_ttl"]:
                    logger.warning(f"OAuth state too old: {age} seconds")
                    raise InvalidStateError("State parameter too old")

                logger.debug(f"OAuth state validated successfully: {state[:8]}...")
                return True

            except json.JSONDecodeError as e:
                logger.error(f"Error parsing stored state data: {e}")
                raise InvalidStateError("Invalid state data format")

        except InvalidStateError:
            raise
        except Exception as e:
            logger.error(f"Error validating OAuth state: {e}")
            raise InvalidStateError(f"State validation error: {e}")

    def build_authorization_url(self) -> Tuple[str, str]:
        """
        Build QuickBooks authorization URL with proper parameters.

        Returns:
            Tuple[str, str]: Authorization URL and state parameter

        Raises:
            QuickBooksOAuthError: If URL generation fails
        """
        try:
            # Generate and store state parameter
            state = self._generate_state()
            if not self._store_state(state):
                raise QuickBooksOAuthError("Failed to store OAuth state")

            # Build authorization parameters
            params = {
                "client_id": self.config["client_id"],
                "scope": self.config["scope"],
                "redirect_uri": self.config["redirect_uri"],
                "response_type": "code",
                "access_type": "offline",
                "state": state,
            }

            # Construct authorization URL
            auth_url = f"{QUICKBOOKS_AUTHORIZATION_URL}?{urlencode(params)}"

            logger.info(f"Authorization URL generated for state: {state[:8]}...")
            logger.debug(f"Authorization URL: {auth_url}")

            return auth_url, state

        except Exception as e:
            logger.error(f"Error building authorization URL: {e}")
            raise QuickBooksOAuthError(f"Failed to build authorization URL: {e}")

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=4, max=10),
        retry=retry_if_exception_type((httpx.RequestError, httpx.TimeoutException)),
    )
    async def exchange_code_for_tokens(
        self, authorization_code: str, state: str, realm_id: str
    ) -> Dict[str, Any]:
        """
        Exchange authorization code for access and refresh tokens.

        Args:
            authorization_code: The authorization code from QuickBooks callback
            state: The state parameter for CSRF validation
            realm_id: The QuickBooks company/realm ID

        Returns:
            Dict[str, Any]: Token response containing access_token, refresh_token, etc.

        Raises:
            InvalidStateError: If state validation fails
            TokenExchangeError: If token exchange fails
        """
        try:
            # Validate state parameter
            self._validate_and_consume_state(state)

            # Prepare token exchange request
            token_data = {
                "grant_type": "authorization_code",
                "code": authorization_code,
                "redirect_uri": self.config["redirect_uri"],
            }

            # Prepare authentication headers
            auth_header = httpx.BasicAuth(
                self.config["client_id"], self.config["client_secret"]
            )

            logger.info(
                f"Exchanging authorization code for tokens (realm_id: {realm_id})"
            )

            # Make token exchange request
            response = await self.http_client.post(
                QUICKBOOKS_TOKEN_URL, data=token_data, auth=auth_header
            )

            # Handle response
            if response.status_code == 200:
                token_response = response.json()

                # Add realm_id to token response
                token_response["realm_id"] = realm_id
                token_response["obtained_at"] = time.time()

                logger.info(f"Token exchange successful for realm_id: {realm_id}")
                logger.debug(f"Token response keys: {list(token_response.keys())}")

                return token_response

            else:
                error_data = (
                    response.json()
                    if response.headers.get("content-type", "").startswith(
                        "application/json"
                    )
                    else {}
                )
                error_code = error_data.get("error", "unknown_error")
                error_description = error_data.get(
                    "error_description", "Unknown error occurred"
                )

                logger.error(
                    f"Token exchange failed: {response.status_code} - {error_code}: {error_description}"
                )

                # Handle specific OAuth errors
                if error_code == "invalid_grant":
                    raise TokenExchangeError(
                        f"Invalid authorization code or expired: {error_description}"
                    )
                elif error_code == "invalid_client":
                    raise TokenExchangeError(
                        f"Invalid client credentials: {error_description}"
                    )
                elif error_code == "invalid_request":
                    raise TokenExchangeError(
                        f"Invalid request parameters: {error_description}"
                    )
                else:
                    raise TokenExchangeError(
                        f"Token exchange failed ({error_code}): {error_description}"
                    )

        except InvalidStateError:
            raise
        except TokenExchangeError:
            raise
        except httpx.RequestError as e:
            logger.error(f"HTTP request error during token exchange: {e}")
            raise TokenExchangeError(f"Network error during token exchange: {e}") from e
        except Exception as e:
            logger.error(f"Unexpected error during token exchange: {e}")
            raise TokenExchangeError(f"Token exchange failed: {e}")

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=4, max=10),
        retry=retry_if_exception_type((httpx.RequestError, httpx.TimeoutException)),
    )
    async def revoke_tokens(self, refresh_token: str) -> bool:
        """
        Revoke QuickBooks tokens.

        Args:
            refresh_token: The refresh token to revoke

        Returns:
            bool: True if revocation successful, False otherwise

        Raises:
            TokenRevocationError: If token revocation fails
        """
        try:
            # Prepare revocation request
            revoke_data = {"token": refresh_token}

            # Prepare authentication headers
            auth_header = httpx.BasicAuth(
                self.config["client_id"], self.config["client_secret"]
            )

            logger.info("Revoking QuickBooks tokens")

            # Make revocation request
            response = await self.http_client.post(
                QUICKBOOKS_REVOKE_URL, data=revoke_data, auth=auth_header
            )

            # Handle response
            if response.status_code == 200:
                logger.info("Token revocation successful")
                return True
            else:
                error_data = (
                    response.json()
                    if response.headers.get("content-type", "").startswith(
                        "application/json"
                    )
                    else {}
                )
                error_code = error_data.get("error", "unknown_error")
                error_description = error_data.get(
                    "error_description", "Unknown error occurred"
                )

                logger.error(
                    f"Token revocation failed: {response.status_code} - {error_code}: {error_description}"
                )

                # Some revocation failures are not critical (e.g., token already revoked)
                if error_code in ["invalid_token", "unsupported_token_type"]:
                    logger.warning(f"Token may already be revoked: {error_description}")
                    return True

                raise TokenRevocationError(
                    f"Token revocation failed ({error_code}): {error_description}"
                )

        except TokenRevocationError:
            raise
        except httpx.RequestError as e:
            logger.error(f"HTTP request error during token revocation: {e}")
            raise TokenRevocationError(f"Network error during token revocation: {e}")
        except Exception as e:
            logger.error(f"Unexpected error during token revocation: {e}")
            raise TokenRevocationError(f"Token revocation failed: {e}")

    def get_oauth_status(self) -> Dict[str, Any]:
        """
        Get current OAuth service status.

        Returns:
            Dict[str, Any]: OAuth service status information
        """
        try:
            redis_health = self.redis_client.ping()

            return {
                "service": "quickbooks_oauth",
                "status": "healthy" if redis_health else "unhealthy",
                "redis_connection": "ok" if redis_health else "failed",
                "configuration": {
                    "environment": self.config["environment"],
                    "client_id": self.config["client_id"][:8] + "...",
                    "redirect_uri": self.config["redirect_uri"],
                    "scope": self.config["scope"],
                },
                "endpoints": {
                    "authorization": QUICKBOOKS_AUTHORIZATION_URL,
                    "token": QUICKBOOKS_TOKEN_URL,
                    "revoke": QUICKBOOKS_REVOKE_URL,
                },
                "timestamp": time.time(),
            }

        except Exception as e:
            logger.error(f"Error getting OAuth status: {e}")
            return {
                "service": "quickbooks_oauth",
                "status": "unhealthy",
                "error": str(e),
                "timestamp": time.time(),
            }

    async def cleanup(self):
        """Clean up resources"""
        try:
            await self.http_client.aclose()
            logger.debug("QuickBooks OAuth service cleaned up")
        except Exception as e:
            logger.error(f"Error during OAuth service cleanup: {e}")


# Utility functions for OAuth operations
async def create_oauth_service() -> QuickBooksOAuthService:
    """
    Create and return a QuickBooks OAuth service instance.

    Returns:
        QuickBooksOAuthService: Configured OAuth service instance
    """
    return QuickBooksOAuthService()


def validate_callback_parameters(
    code: Optional[str],
    state: Optional[str],
    realm_id: Optional[str],
    error: Optional[str] = None,
) -> Tuple[str, str, str]:
    """
    Validate OAuth callback parameters.

    Args:
        code: Authorization code from callback
        state: State parameter from callback
        realm_id: Realm ID from callback
        error: Error parameter from callback (if any)

    Returns:
        Tuple[str, str, str]: Validated code, state, and realm_id

    Raises:
        QuickBooksOAuthError: If validation fails
    """
    # Check for OAuth errors
    if error:
        logger.error(f"OAuth callback error: {error}")
        raise QuickBooksOAuthError(f"OAuth authorization failed: {error}")

    # Validate required parameters
    if not code:
        raise QuickBooksOAuthError("Missing authorization code in callback")

    if not state:
        raise QuickBooksOAuthError("Missing state parameter in callback")

    if not realm_id:
        raise QuickBooksOAuthError("Missing realm_id in callback")

    logger.debug(
        f"Callback parameters validated: code={code[:8]}..., state={state[:8]}..., realm_id={realm_id}"
    )

    return code, state, realm_id


def parse_callback_url(callback_url: str) -> Dict[str, str]:
    """
    Parse OAuth callback URL and extract parameters.

    Args:
        callback_url: The full callback URL with parameters

    Returns:
        Dict[str, str]: Parsed callback parameters

    Raises:
        QuickBooksOAuthError: If URL parsing fails
    """
    try:
        parsed_url = urlparse(callback_url)
        params = parse_qs(parsed_url.query)

        # Extract single values from parameter lists
        result = {}
        for key, values in params.items():
            if values:
                result[key] = values[0]

        logger.debug(f"Callback URL parsed: {list(result.keys())}")
        return result

    except Exception as e:
        logger.error(f"Error parsing callback URL: {e}")
        raise QuickBooksOAuthError(f"Failed to parse callback URL: {e}")
