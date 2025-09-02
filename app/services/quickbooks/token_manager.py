"""
QuickBooks Token Manager

This module implements comprehensive token management for QuickBooks OAuth2 integration,
including secure storage in Redis, automatic refresh functionality, and proper error handling.
"""

import base64
import hashlib
import logging
import time
from datetime import datetime
from typing import Any, Dict, Optional

import httpx
from cryptography.fernet import Fernet
from tenacity import (
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

from app.config.settings import settings
from app.database.connection import get_redis_client

logger = logging.getLogger(__name__)


class TokenManagerError(Exception):
    """Base exception for token manager errors"""

    pass


class TokenExpiredError(TokenManagerError):
    """Raised when token is expired and cannot be refreshed"""

    pass


class TokenRefreshError(TokenManagerError):
    """Raised when token refresh fails"""

    pass


class TokenStorageError(TokenManagerError):
    """Raised when token storage operations fail"""

    pass


class QuickBooksTokenManager:
    """
    Manages QuickBooks OAuth2 tokens with Redis storage and automatic refresh.

    Features:
    - Secure token storage with optional encryption
    - Automatic token refresh before expiration
    - Health monitoring and metrics collection
    - Proper error handling and logging
    """

    # Redis key prefixes
    ACCESS_TOKEN_KEY = "quickbooks:access_token"
    REFRESH_TOKEN_KEY = "quickbooks:refresh_token"
    EXPIRES_AT_KEY = "quickbooks:expires_at"
    COMPANY_ID_KEY = "quickbooks:company_id"
    TOKEN_TYPE_KEY = "quickbooks:token_type"
    SCOPE_KEY = "quickbooks:scope"
    REFRESH_COUNT_KEY = "quickbooks:refresh_count"
    LAST_REFRESH_KEY = "quickbooks:last_refresh"

    # QuickBooks OAuth2 endpoints
    TOKEN_REFRESH_URL = "https://oauth.platform.intuit.com/oauth2/v1/tokens/bearer"
    TOKEN_REVOKE_URL = "https://developer.api.intuit.com/v2/oauth2/tokens/revoke"

    def __init__(self):
        """Initialize the token manager with configuration and Redis client"""
        self.redis_client = get_redis_client()
        self.config = settings.get_quickbooks_config()
        self.encryption_enabled = self.config.get("token_encryption_enabled", True)
        self.auto_refresh_enabled = self.config.get("auto_refresh_enabled", True)
        self.refresh_threshold_minutes = self.config.get(
            "refresh_threshold_minutes", 10
        )
        self.access_token_ttl = self.config.get("access_token_ttl", 3600)
        self.refresh_token_ttl = self.config.get(
            "refresh_token_ttl", 8726400
        )  # 101 days
        self.max_retry_attempts = self.config.get("max_retry_attempts", 3)
        self.retry_delay = self.config.get("retry_delay", 5)
        self.request_timeout = self.config.get("request_timeout", 30)

        # Initialize encryption if enabled
        self._encryption_key = None
        if self.encryption_enabled:
            self._init_encryption()

    def _init_encryption(self) -> None:
        """Initialize encryption key for token storage"""
        try:
            # Use encryption key from settings or generate from secret key
            encryption_key = settings.security.encryption_key
            if not encryption_key:
                # Generate key from secret key for consistency
                secret_bytes = settings.security.secret_key.encode()
                key_bytes = hashlib.sha256(secret_bytes).digest()
                encryption_key = base64.urlsafe_b64encode(key_bytes).decode()

            self._encryption_key = Fernet(encryption_key.encode())
            logger.info("Token encryption initialized successfully")

        except Exception as e:
            logger.error(f"Failed to initialize token encryption: {e}")
            self.encryption_enabled = False
            self._encryption_key = None

    def _encrypt_value(self, value: str) -> str:
        """Encrypt a value for secure storage"""
        if not self.encryption_enabled or not self._encryption_key:
            return value

        try:
            encrypted_bytes = self._encryption_key.encrypt(value.encode())
            return base64.urlsafe_b64encode(encrypted_bytes).decode()
        except Exception as e:
            logger.error(f"Failed to encrypt value: {e}")
            return value

    def _decrypt_value(self, encrypted_value: str) -> str:
        """Decrypt a value from storage"""
        if not self.encryption_enabled or not self._encryption_key:
            return encrypted_value

        try:
            encrypted_bytes = base64.urlsafe_b64decode(encrypted_value.encode())
            decrypted_bytes = self._encryption_key.decrypt(encrypted_bytes)
            return decrypted_bytes.decode()
        except Exception as e:
            logger.error(f"Failed to decrypt value: {e}")
            return encrypted_value

    def _set_redis_value(self, key: str, value: str, ttl: Optional[int] = None) -> bool:
        """Set a value in Redis with optional TTL"""
        try:
            encrypted_value = self._encrypt_value(value)
            if ttl:
                return self.redis_client.set(key, encrypted_value, ex=ttl)
            else:
                return self.redis_client.set(key, encrypted_value)
        except Exception as e:
            logger.error(f"Failed to set Redis value for key {key}: {e}")
            raise TokenStorageError(f"Failed to store token data: {e}") from e

    def _get_redis_value(self, key: str) -> Optional[str]:
        """Get a value from Redis and decrypt if needed"""
        try:
            encrypted_value = self.redis_client.get(key)
            if encrypted_value is None:
                return None
            return self._decrypt_value(encrypted_value)
        except Exception as e:
            logger.error(f"Failed to get Redis value for key {key}: {e}")
            raise TokenStorageError(f"Failed to retrieve token data: {e}") from e

    def _delete_redis_key(self, key: str) -> bool:
        """Delete a key from Redis"""
        try:
            return bool(self.redis_client.delete(key))
        except Exception as e:
            logger.error(f"Failed to delete Redis key {key}: {e}")
            return False

    def store_tokens(
        self,
        access_token: str,
        refresh_token: str,
        expires_in: int,
        token_type: str = "Bearer",
        scope: Optional[str] = None,
        company_id: Optional[str] = None,
    ) -> bool:
        """
        Store OAuth tokens in Redis with proper TTL and encryption.

        Args:
            access_token: The access token
            refresh_token: The refresh token
            expires_in: Token expiration time in seconds
            token_type: Token type (usually "Bearer")
            scope: Token scope
            company_id: QuickBooks company/realm ID

        Returns:
            bool: True if tokens were stored successfully
        """
        try:
            # Calculate expiration timestamp
            expires_at = int(time.time()) + expires_in

            # Store all token data with appropriate TTLs
            success = all(
                [
                    self._set_redis_value(
                        self.ACCESS_TOKEN_KEY, access_token, self.access_token_ttl
                    ),
                    self._set_redis_value(
                        self.REFRESH_TOKEN_KEY, refresh_token, self.refresh_token_ttl
                    ),
                    self._set_redis_value(
                        self.EXPIRES_AT_KEY, str(expires_at), self.refresh_token_ttl
                    ),
                    self._set_redis_value(
                        self.TOKEN_TYPE_KEY, token_type, self.refresh_token_ttl
                    ),
                ]
            )

            # Store optional fields
            if scope:
                success = success and self._set_redis_value(
                    self.SCOPE_KEY, scope, self.refresh_token_ttl
                )

            if company_id:
                success = success and self._set_redis_value(
                    self.COMPANY_ID_KEY, company_id, self.refresh_token_ttl
                )

            if success:
                # Update metrics
                self._increment_refresh_count()
                self._set_redis_value(
                    self.LAST_REFRESH_KEY, str(int(time.time())), self.refresh_token_ttl
                )

                logger.info(
                    f"Tokens stored successfully. Expires at: {datetime.fromtimestamp(expires_at)}"
                )
                return True
            else:
                logger.error("Failed to store some token data")
                return False

        except Exception as e:
            logger.error(f"Failed to store tokens: {e}")
            raise TokenStorageError(f"Token storage failed: {e}") from e

    def get_access_token(self) -> Optional[str]:
        """
        Get the current access token if it exists and is valid.

        Returns:
            str: The access token, or None if not available or expired
        """
        try:
            if not self.token_exists():
                return None

            if self.is_token_expired():
                logger.warning("Access token is expired")
                return None

            return self._get_redis_value(self.ACCESS_TOKEN_KEY)

        except Exception as e:
            logger.error(f"Failed to get access token: {e}")
            return None

    def get_refresh_token(self) -> Optional[str]:
        """
        Get the current refresh token.

        Returns:
            str: The refresh token, or None if not available
        """
        try:
            return self._get_redis_value(self.REFRESH_TOKEN_KEY)
        except Exception as e:
            logger.error(f"Failed to get refresh token: {e}")
            return None

    def get_company_id(self) -> Optional[str]:
        """
        Get the QuickBooks company/realm ID.

        Returns:
            str: The company ID, or None if not available
        """
        try:
            return self._get_redis_value(self.COMPANY_ID_KEY)
        except Exception as e:
            logger.error(f"Failed to get company ID: {e}")
            return None

    def get_token_info(self) -> Dict[str, Any]:
        """
        Get comprehensive token information.

        Returns:
            dict: Token information including expiration, type, scope, etc.
        """
        try:
            expires_at_str = self._get_redis_value(self.EXPIRES_AT_KEY)
            expires_at = int(expires_at_str) if expires_at_str else None

            return {
                "has_access_token": bool(self._get_redis_value(self.ACCESS_TOKEN_KEY)),
                "has_refresh_token": bool(
                    self._get_redis_value(self.REFRESH_TOKEN_KEY)
                ),
                "expires_at": expires_at,
                "expires_at_datetime": datetime.fromtimestamp(expires_at)
                if expires_at
                else None,
                "is_expired": self.is_token_expired(),
                "needs_refresh": self.needs_refresh(),
                "token_type": self._get_redis_value(self.TOKEN_TYPE_KEY),
                "scope": self._get_redis_value(self.SCOPE_KEY),
                "company_id": self._get_redis_value(self.COMPANY_ID_KEY),
                "refresh_count": self._get_refresh_count(),
                "last_refresh": self._get_last_refresh_time(),
            }

        except Exception as e:
            logger.error(f"Failed to get token info: {e}")
            return {"error": str(e)}

    def delete_tokens(self) -> bool:
        """
        Delete all stored tokens and related data.

        Returns:
            bool: True if all tokens were deleted successfully
        """
        try:
            keys_to_delete = [
                self.ACCESS_TOKEN_KEY,
                self.REFRESH_TOKEN_KEY,
                self.EXPIRES_AT_KEY,
                self.TOKEN_TYPE_KEY,
                self.SCOPE_KEY,
                self.COMPANY_ID_KEY,
                self.REFRESH_COUNT_KEY,
                self.LAST_REFRESH_KEY,
            ]

            deleted_count = self.redis_client.delete(*keys_to_delete)
            logger.info(f"Deleted {deleted_count} token-related keys")
            return deleted_count > 0

        except Exception as e:
            logger.error(f"Failed to delete tokens: {e}")
            return False

    def token_exists(self) -> bool:
        """
        Check if valid tokens exist in storage.

        Returns:
            bool: True if both access and refresh tokens exist
        """
        try:
            has_access = bool(self._get_redis_value(self.ACCESS_TOKEN_KEY))
            has_refresh = bool(self._get_redis_value(self.REFRESH_TOKEN_KEY))
            return has_access and has_refresh
        except Exception as e:
            logger.error(f"Failed to check token existence: {e}")
            return False

    def is_token_expired(self) -> bool:
        """
        Check if the access token is expired.

        Returns:
            bool: True if token is expired or expiration time is not available
        """
        try:
            expires_at_str = self._get_redis_value(self.EXPIRES_AT_KEY)
            if not expires_at_str:
                return True

            expires_at = int(expires_at_str)
            current_time = int(time.time())

            return current_time >= expires_at

        except Exception as e:
            logger.error(f"Failed to check token expiration: {e}")
            return True

    def needs_refresh(self) -> bool:
        """
        Check if token needs refresh (expires within threshold).

        Returns:
            bool: True if token should be refreshed
        """
        try:
            if not self.auto_refresh_enabled:
                return False

            expires_at_str = self._get_redis_value(self.EXPIRES_AT_KEY)
            if not expires_at_str:
                return True

            expires_at = int(expires_at_str)
            current_time = int(time.time())
            threshold_time = current_time + (self.refresh_threshold_minutes * 60)

            return expires_at <= threshold_time

        except Exception as e:
            logger.error(f"Failed to check refresh need: {e}")
            return True

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=4, max=10),
        retry=retry_if_exception_type(httpx.RequestError),
    )
    async def refresh_access_token(self) -> bool:
        """
        Refresh the access token using the refresh token.

        Returns:
            bool: True if token was refreshed successfully
        """
        try:
            refresh_token = self.get_refresh_token()
            if not refresh_token:
                raise TokenRefreshError("No refresh token available")

            # Prepare refresh request
            auth = (self.config["client_id"], self.config["client_secret"])
            headers = {
                "Accept": "application/json",
                "Content-Type": "application/x-www-form-urlencoded",
            }
            data = {
                "grant_type": "refresh_token",
                "refresh_token": refresh_token,
            }

            # Make refresh request
            async with httpx.AsyncClient(timeout=self.request_timeout) as client:
                response = await client.post(
                    self.TOKEN_REFRESH_URL, auth=auth, headers=headers, data=data
                )

            if response.status_code != 200:
                error_msg = f"Token refresh failed with status {response.status_code}: {response.text}"
                logger.error(error_msg)
                raise TokenRefreshError(error_msg)

            # Parse response
            token_data = response.json()

            # Validate response
            required_fields = ["access_token", "refresh_token", "expires_in"]
            if not all(field in token_data for field in required_fields):
                raise TokenRefreshError(
                    "Invalid token response: missing required fields"
                )

            # Store new tokens
            success = self.store_tokens(
                access_token=token_data["access_token"],
                refresh_token=token_data["refresh_token"],
                expires_in=token_data["expires_in"],
                token_type=token_data.get("token_type", "Bearer"),
                scope=token_data.get("scope"),
                company_id=self.get_company_id(),  # Preserve existing company ID
            )

            if success:
                logger.info("Access token refreshed successfully")
                return True
            else:
                raise TokenRefreshError("Failed to store refreshed tokens")

        except TokenRefreshError:
            raise
        except Exception as e:
            logger.error(f"Unexpected error during token refresh: {e}")
            raise TokenRefreshError(f"Token refresh failed: {e}") from e

    async def revoke_tokens(self) -> bool:
        """
        Revoke the current tokens with QuickBooks.

        Returns:
            bool: True if tokens were revoked successfully
        """
        try:
            refresh_token = self.get_refresh_token()
            if not refresh_token:
                logger.warning("No refresh token to revoke")
                return True  # Consider it successful if no token exists

            # Prepare revoke request
            auth = (self.config["client_id"], self.config["client_secret"])
            headers = {
                "Accept": "application/json",
                "Content-Type": "application/x-www-form-urlencoded",
            }
            data = {
                "token": refresh_token,
            }

            # Make revoke request
            async with httpx.AsyncClient(timeout=self.request_timeout) as client:
                response = await client.post(
                    self.TOKEN_REVOKE_URL, auth=auth, headers=headers, data=data
                )

            # QuickBooks returns 200 for successful revocation
            if response.status_code == 200:
                logger.info("Tokens revoked successfully with QuickBooks")
                # Delete local tokens
                self.delete_tokens()
                return True
            else:
                logger.error(
                    f"Token revocation failed with status {response.status_code}: {response.text}"
                )
                return False

        except Exception as e:
            logger.error(f"Failed to revoke tokens: {e}")
            return False

    def _increment_refresh_count(self) -> None:
        """Increment the token refresh counter"""
        try:
            self.redis_client.incr(self.REFRESH_COUNT_KEY)
        except Exception as e:
            logger.error(f"Failed to increment refresh count: {e}")

    def _get_refresh_count(self) -> int:
        """Get the current refresh count"""
        try:
            count_str = self.redis_client.get(self.REFRESH_COUNT_KEY)
            return int(count_str) if count_str else 0
        except Exception as e:
            logger.error(f"Failed to get refresh count: {e}")
            return 0

    def _get_last_refresh_time(self) -> Optional[datetime]:
        """Get the last refresh timestamp"""
        try:
            timestamp_str = self._get_redis_value(self.LAST_REFRESH_KEY)
            if timestamp_str:
                return datetime.fromtimestamp(int(timestamp_str))
            return None
        except Exception as e:
            logger.error(f"Failed to get last refresh time: {e}")
            return None

    def get_health_status(self) -> Dict[str, Any]:
        """
        Get health status for monitoring and diagnostics.

        Returns:
            dict: Health status information
        """
        try:
            token_info = self.get_token_info()

            # Determine overall health
            has_tokens = token_info.get("has_access_token", False) and token_info.get(
                "has_refresh_token", False
            )
            is_healthy = has_tokens and not token_info.get("is_expired", True)

            return {
                "status": "healthy" if is_healthy else "unhealthy",
                "has_tokens": has_tokens,
                "is_expired": token_info.get("is_expired", True),
                "needs_refresh": token_info.get("needs_refresh", True),
                "expires_at": token_info.get("expires_at_datetime"),
                "company_id": token_info.get("company_id"),
                "refresh_count": token_info.get("refresh_count", 0),
                "last_refresh": token_info.get("last_refresh"),
                "auto_refresh_enabled": self.auto_refresh_enabled,
                "encryption_enabled": self.encryption_enabled,
                "timestamp": datetime.now(),
            }

        except Exception as e:
            logger.error(f"Failed to get health status: {e}")
            return {
                "status": "error",
                "error": str(e),
                "timestamp": datetime.now(),
            }

    async def ensure_valid_token(self) -> Optional[str]:
        """
        Ensure a valid access token is available, refreshing if necessary.

        Returns:
            str: Valid access token, or None if unable to obtain one
        """
        try:
            # Check if we have a valid token
            if not self.token_exists():
                logger.warning("No tokens available")
                return None

            # If token is expired or needs refresh, try to refresh
            if self.is_token_expired() or self.needs_refresh():
                logger.info("Token needs refresh, attempting refresh...")
                success = await self.refresh_access_token()
                if not success:
                    logger.error("Failed to refresh token")
                    return None

            # Return the current access token
            return self.get_access_token()

        except Exception as e:
            logger.error(f"Failed to ensure valid token: {e}")
            return None


# Global token manager instance
_token_manager: Optional[QuickBooksTokenManager] = None


def get_token_manager() -> QuickBooksTokenManager:
    """Get or create the global token manager instance"""
    global _token_manager
    if _token_manager is None:
        _token_manager = QuickBooksTokenManager()
    return _token_manager


# Utility functions for common token operations
async def get_valid_access_token() -> Optional[str]:
    """Get a valid access token, refreshing if necessary"""
    token_manager = get_token_manager()
    return await token_manager.ensure_valid_token()


def check_token_health() -> Dict[str, Any]:
    """Check token health status"""
    token_manager = get_token_manager()
    return token_manager.get_health_status()


async def refresh_tokens_if_needed() -> bool:
    """Refresh tokens if they need refreshing"""
    token_manager = get_token_manager()
    if token_manager.needs_refresh():
        return await token_manager.refresh_access_token()
    return True


def clear_all_tokens() -> bool:
    """Clear all stored tokens"""
    token_manager = get_token_manager()
    return token_manager.delete_tokens()
