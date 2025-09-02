"""
FastAPI endpoints for QuickBooks OAuth2 flow.

This module implements the complete QuickBooks OAuth2 authorization flow including:
- Authorization URL generation and redirect
- OAuth callback handling and token exchange
- Token refresh and revocation
- OAuth status monitoring and health checks

The implementation follows FastAPI best practices with dependency injection,
proper error handling, and integration with the existing health check system.
"""

import logging
import secrets
import time
import urllib.parse
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional

import httpx
from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.responses import JSONResponse, RedirectResponse
from pydantic import BaseModel, Field
from tenacity import (
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

from app.api.health import verify_system_health
from app.config.settings import settings
from app.database.connection import (
    get_redis_client,
)

# Configure logging
logger = logging.getLogger(__name__)

# Create router
router = APIRouter(prefix="/oauth", tags=["quickbooks-oauth"])

# QuickBooks OAuth2 endpoints
QB_AUTHORIZATION_URL = "https://appcenter.intuit.com/connect/oauth2"
QB_TOKEN_URL = "https://oauth.platform.intuit.com/oauth2/v1/tokens/bearer"
QB_REVOKE_URL = "https://developer.api.intuit.com/v2/oauth2/tokens/revoke"
QB_DISCOVERY_URL = "https://appcenter.intuit.com/api/v1/OpenID_sandbox"

# Redis key patterns
REDIS_STATE_KEY = "quickbooks:oauth:state:{state}"
REDIS_ACCESS_TOKEN_KEY = "quickbooks:access_token"
REDIS_REFRESH_TOKEN_KEY = "quickbooks:refresh_token"
REDIS_TOKEN_EXPIRES_KEY = "quickbooks:token_expires"
REDIS_COMPANY_ID_KEY = "quickbooks:company_id"
REDIS_RATE_LIMIT_KEY = "quickbooks:rate_limit:{window}"


class QuickBooksOAuthError(Exception):
    """Custom exception for QuickBooks OAuth errors"""

    pass


class QuickBooksTokenError(Exception):
    """Custom exception for QuickBooks token errors"""

    pass


# Pydantic models for request/response validation
class OAuthState(BaseModel):
    """OAuth state parameter model"""

    state: str = Field(..., description="OAuth state parameter")
    timestamp: float = Field(..., description="State creation timestamp")
    redirect_uri: str = Field(..., description="Original redirect URI")


class TokenResponse(BaseModel):
    """OAuth token response model"""

    access_token: str = Field(..., description="Access token")
    refresh_token: str = Field(..., description="Refresh token")
    token_type: str = Field(default="Bearer", description="Token type")
    expires_in: int = Field(..., description="Token expiration in seconds")
    scope: str = Field(..., description="Token scope")
    realm_id: str = Field(..., description="QuickBooks company/realm ID")


class OAuthStatusResponse(BaseModel):
    """OAuth status response model"""

    authenticated: bool = Field(..., description="Whether user is authenticated")
    company_id: Optional[str] = Field(None, description="QuickBooks company ID")
    token_expires_at: Optional[datetime] = Field(
        None, description="Token expiration time"
    )
    token_expires_in: Optional[int] = Field(
        None, description="Seconds until token expires"
    )
    needs_refresh: bool = Field(
        default=False, description="Whether token needs refresh"
    )
    last_refresh: Optional[datetime] = Field(
        None, description="Last token refresh time"
    )
    scope: Optional[str] = Field(None, description="Current token scope")


class RefreshTokenRequest(BaseModel):
    """Token refresh request model"""

    force: bool = Field(default=False, description="Force refresh even if not needed")


class RefreshTokenResponse(BaseModel):
    """Token refresh response model"""

    success: bool = Field(..., description="Whether refresh was successful")
    new_expires_at: Optional[datetime] = Field(
        None, description="New token expiration time"
    )
    message: str = Field(..., description="Status message")


class RevokeTokenResponse(BaseModel):
    """Token revocation response model"""

    success: bool = Field(..., description="Whether revocation was successful")
    message: str = Field(..., description="Status message")


class QuickBooksErrorResponse(BaseModel):
    """QuickBooks API error response model"""

    error: str = Field(..., description="Error code")
    error_description: str = Field(..., description="Error description")
    detail: Optional[str] = Field(None, description="Additional error details")


# Dependency functions
async def get_redis_client_dep():
    """Dependency to get Redis client"""
    try:
        return get_redis_client()
    except Exception as e:
        logger.error(f"Failed to get Redis client: {e}")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Redis service unavailable",
        ) from e


async def get_http_client():
    """Dependency to get HTTP client for QuickBooks API calls"""
    timeout = httpx.Timeout(settings.quickbooks.request_timeout)
    return httpx.AsyncClient(timeout=timeout)


async def verify_quickbooks_config():
    """Dependency to verify QuickBooks configuration"""
    if not settings.quickbooks.client_id or not settings.quickbooks.client_secret:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="QuickBooks OAuth not configured",
        )
    return True


# Rate limiting decorator
def rate_limit_check(redis_client, window_key: str, limit: int, window: int) -> bool:
    """Check if request is within rate limits"""
    try:
        current_count = redis_client.get(window_key)
        if current_count is None:
            redis_client.setex(window_key, window, 1)
            return True

        if int(current_count) >= limit:
            return False

        redis_client.incr(window_key)
        return True
    except Exception as e:
        logger.error(f"Rate limit check failed: {e}")
        return True  # Allow request if rate limiting fails


# Token management functions
async def store_tokens(
    redis_client,
    access_token: str,
    refresh_token: str,
    expires_in: int,
    company_id: str,
    scope: str = None,
):
    """Store OAuth tokens in Redis"""
    try:
        expires_at = datetime.now(timezone.utc) + timedelta(seconds=expires_in)

        # Store tokens with appropriate TTL
        redis_client.setex(REDIS_ACCESS_TOKEN_KEY, expires_in, access_token)
        redis_client.setex(
            REDIS_REFRESH_TOKEN_KEY,
            settings.quickbooks.refresh_token_ttl,
            refresh_token,
        )
        redis_client.setex(REDIS_TOKEN_EXPIRES_KEY, expires_in, expires_at.isoformat())
        redis_client.setex(
            REDIS_COMPANY_ID_KEY, settings.quickbooks.refresh_token_ttl, company_id
        )

        if scope:
            redis_client.setex("quickbooks:scope", expires_in, scope)

        logger.info(f"Stored QuickBooks tokens for company {company_id}")

    except Exception as e:
        logger.error(f"Failed to store tokens: {e}")
        raise QuickBooksTokenError(f"Token storage failed: {e}")


async def get_stored_tokens(redis_client) -> Optional[Dict[str, Any]]:
    """Retrieve stored tokens from Redis"""
    try:
        access_token = redis_client.get(REDIS_ACCESS_TOKEN_KEY)
        refresh_token = redis_client.get(REDIS_REFRESH_TOKEN_KEY)
        expires_at_str = redis_client.get(REDIS_TOKEN_EXPIRES_KEY)
        company_id = redis_client.get(REDIS_COMPANY_ID_KEY)
        scope = redis_client.get("quickbooks:scope")

        if not access_token or not refresh_token:
            return None

        expires_at = None
        if expires_at_str:
            expires_at = datetime.fromisoformat(expires_at_str)

        return {
            "access_token": access_token,
            "refresh_token": refresh_token,
            "expires_at": expires_at,
            "company_id": company_id,
            "scope": scope,
        }

    except Exception as e:
        logger.error(f"Failed to retrieve tokens: {e}")
        return None


async def delete_stored_tokens(redis_client):
    """Delete all stored tokens from Redis"""
    try:
        keys_to_delete = [
            REDIS_ACCESS_TOKEN_KEY,
            REDIS_REFRESH_TOKEN_KEY,
            REDIS_TOKEN_EXPIRES_KEY,
            REDIS_COMPANY_ID_KEY,
            "quickbooks:scope",
        ]

        for key in keys_to_delete:
            redis_client.delete(key)

        logger.info("Deleted all QuickBooks tokens")

    except Exception as e:
        logger.error(f"Failed to delete tokens: {e}")
        raise QuickBooksTokenError(f"Token deletion failed: {e}")


async def is_token_expired(redis_client) -> bool:
    """Check if the current token is expired"""
    try:
        expires_at_str = redis_client.get(REDIS_TOKEN_EXPIRES_KEY)
        if not expires_at_str:
            return True

        expires_at = datetime.fromisoformat(expires_at_str)
        return datetime.now(timezone.utc) >= expires_at

    except Exception as e:
        logger.error(f"Failed to check token expiration: {e}")
        return True


async def needs_token_refresh(redis_client) -> bool:
    """Check if token needs refresh (within threshold)"""
    try:
        expires_at_str = redis_client.get(REDIS_TOKEN_EXPIRES_KEY)
        if not expires_at_str:
            return True

        expires_at = datetime.fromisoformat(expires_at_str)
        threshold = timedelta(minutes=settings.quickbooks.refresh_threshold_minutes)

        return datetime.now(timezone.utc) >= (expires_at - threshold)

    except Exception as e:
        logger.error(f"Failed to check refresh need: {e}")
        return True


from app.utils.circuit_breaker import QUICKBOOKS_CIRCUIT_BREAKER


@QUICKBOOKS_CIRCUIT_BREAKER
@retry(
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=1, min=4, max=10),
    retry=retry_if_exception_type(httpx.RequestError),
)
async def refresh_access_token(redis_client, http_client: httpx.AsyncClient) -> bool:
    """Refresh the access token using the refresh token"""
    try:
        tokens = await get_stored_tokens(redis_client)
        if not tokens or not tokens.get("refresh_token"):
            logger.error("No refresh token available")
            return False

        # Prepare refresh request
        data = {"grant_type": "refresh_token", "refresh_token": tokens["refresh_token"]}

        headers = {
            "Accept": "application/json",
            "Content-Type": "application/x-www-form-urlencoded",
        }

        # Make refresh request
        response = await http_client.post(
            QB_TOKEN_URL,
            data=data,
            headers=headers,
            auth=(settings.quickbooks.client_id, settings.quickbooks.client_secret),
        )

        if response.status_code != 200:
            logger.error(
                f"Token refresh failed: {response.status_code} - {response.text}"
            )
            return False

        token_data = response.json()

        # Store new tokens
        await store_tokens(
            redis_client,
            token_data["access_token"],
            token_data.get(
                "refresh_token", tokens["refresh_token"]
            ),  # Some providers don't return new refresh token
            token_data["expires_in"],
            tokens["company_id"],
            token_data.get("scope"),
        )

        logger.info("Successfully refreshed QuickBooks access token")
        return True

    except Exception as e:
        logger.error(f"Token refresh failed: {e}")
        return False


# OAuth endpoints
@router.get("/authorize", summary="Initiate QuickBooks OAuth authorization")
async def authorize(
    request: Request,
    redis_client=Depends(get_redis_client_dep),
    _config_check=Depends(verify_quickbooks_config),
    _health_check=Depends(verify_system_health),
):
    """
    Initiate QuickBooks OAuth2 authorization flow.

    This endpoint generates a secure authorization URL and redirects the user
    to QuickBooks for authentication and authorization.

    Returns:
        RedirectResponse: Redirect to QuickBooks authorization page
    """
    try:
        # Rate limiting check
        window_key = REDIS_RATE_LIMIT_KEY.format(window=int(time.time() // 60))
        if not rate_limit_check(
            redis_client, window_key, 10, 60
        ):  # 10 requests per minute for OAuth
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Rate limit exceeded for OAuth requests",
            )

        # Generate secure state parameter
        state = secrets.token_urlsafe(32)

        # Store state in Redis with TTL
        state_data = OAuthState(
            state=state,
            timestamp=time.time(),
            redirect_uri=settings.quickbooks.redirect_uri,
        )

        state_key = REDIS_STATE_KEY.format(state=state)
        redis_client.setex(state_key, settings.quickbooks.state_ttl, state_data.json())

        # Build authorization URL
        auth_params = {
            "client_id": settings.quickbooks.client_id,
            "scope": settings.quickbooks.scope,
            "redirect_uri": settings.quickbooks.redirect_uri,
            "response_type": "code",
            "access_type": "offline",
            "state": state,
        }

        auth_url = f"{QB_AUTHORIZATION_URL}?{urllib.parse.urlencode(auth_params)}"

        logger.info(f"Generated QuickBooks authorization URL with state: {state}")

        return RedirectResponse(url=auth_url, status_code=status.HTTP_302_FOUND)

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Authorization initiation failed: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to initiate authorization: {str(e)}",
        )


@router.get("/callback", summary="Handle QuickBooks OAuth callback")
async def oauth_callback(
    code: str = Query(..., description="Authorization code from QuickBooks"),
    state: str = Query(..., description="State parameter for CSRF protection"),
    realmId: str = Query(..., description="QuickBooks company/realm ID"),
    error: Optional[str] = Query(
        None, description="Error code if authorization failed"
    ),
    error_description: Optional[str] = Query(None, description="Error description"),
    redis_client=Depends(get_redis_client_dep),
    http_client: httpx.AsyncClient = Depends(get_http_client),
    _config_check=Depends(verify_quickbooks_config),
):
    """
    Handle OAuth callback from QuickBooks.

    This endpoint processes the authorization callback, validates the state parameter,
    exchanges the authorization code for tokens, and stores them securely.

    Args:
        code: Authorization code from QuickBooks
        state: State parameter for CSRF protection
        realmId: QuickBooks company/realm ID
        error: Error code if authorization failed
        error_description: Error description if authorization failed

    Returns:
        JSONResponse: Success response with company information
    """
    try:
        # Check for OAuth errors
        if error:
            logger.error(f"OAuth authorization failed: {error} - {error_description}")
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=QuickBooksErrorResponse(
                    error=error,
                    error_description=error_description or "Authorization failed",
                ).dict(),
            )

        # Validate state parameter
        state_key = REDIS_STATE_KEY.format(state=state)
        stored_state_data = redis_client.get(state_key)

        if not stored_state_data:
            logger.error(f"Invalid or expired state parameter: {state}")
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid or expired state parameter",
            )

        # Clean up state
        redis_client.delete(state_key)

        # Exchange authorization code for tokens
        token_data = {
            "grant_type": "authorization_code",
            "code": code,
            "redirect_uri": settings.quickbooks.redirect_uri,
        }

        headers = {
            "Accept": "application/json",
            "Content-Type": "application/x-www-form-urlencoded",
        }

        response = await http_client.post(
            QB_TOKEN_URL,
            data=token_data,
            headers=headers,
            auth=(settings.quickbooks.client_id, settings.quickbooks.client_secret),
        )

        if response.status_code != 200:
            logger.error(
                f"Token exchange failed: {response.status_code} - {response.text}"
            )
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Failed to exchange authorization code for tokens",
            )

        token_response = response.json()

        # Store tokens
        await store_tokens(
            redis_client,
            token_response["access_token"],
            token_response["refresh_token"],
            token_response["expires_in"],
            realmId,
            token_response.get("scope"),
        )

        logger.info(f"Successfully completed OAuth flow for company {realmId}")

        return JSONResponse(
            status_code=status.HTTP_200_OK,
            content={
                "success": True,
                "message": "QuickBooks authorization completed successfully",
                "company_id": realmId,
                "scope": token_response.get("scope"),
                "expires_in": token_response["expires_in"],
            },
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"OAuth callback processing failed: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to process OAuth callback: {str(e)}",
        ) from e


@router.post(
    "/refresh",
    response_model=RefreshTokenResponse,
    summary="Refresh QuickBooks access token",
)
async def refresh_token(
    request: RefreshTokenRequest = RefreshTokenRequest(),
    redis_client=Depends(get_redis_client_dep),
    http_client: httpx.AsyncClient = Depends(get_http_client),
    _config_check=Depends(verify_quickbooks_config),
):
    """
    Manually refresh the QuickBooks access token.

    This endpoint allows manual token refresh for administrative purposes
    or when automatic refresh fails.

    Args:
        request: Token refresh request parameters

    Returns:
        RefreshTokenResponse: Refresh operation result
    """
    try:
        # Check if tokens exist
        tokens = await get_stored_tokens(redis_client)
        if not tokens:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="No QuickBooks tokens found",
            )

        # Check if refresh is needed (unless forced)
        if not request.force and not await needs_token_refresh(redis_client):
            return RefreshTokenResponse(
                success=True,
                new_expires_at=tokens.get("expires_at"),
                message="Token refresh not needed",
            )

        # Perform token refresh
        success = await refresh_access_token(redis_client, http_client)

        if success:
            # Get updated token info
            updated_tokens = await get_stored_tokens(redis_client)
            return RefreshTokenResponse(
                success=True,
                new_expires_at=updated_tokens.get("expires_at")
                if updated_tokens
                else None,
                message="Token refreshed successfully",
            )
        else:
            return RefreshTokenResponse(success=False, message="Token refresh failed")

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Token refresh failed: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Token refresh failed: {str(e)}",
        )


@router.delete(
    "/revoke", response_model=RevokeTokenResponse, summary="Revoke QuickBooks tokens"
)
async def revoke_tokens(
    redis_client=Depends(get_redis_client_dep),
    http_client: httpx.AsyncClient = Depends(get_http_client),
    _config_check=Depends(verify_quickbooks_config),
):
    """
    Revoke QuickBooks OAuth tokens.

    This endpoint revokes the current access and refresh tokens with QuickBooks
    and removes them from local storage.

    Returns:
        RevokeTokenResponse: Revocation operation result
    """
    try:
        # Get current tokens
        tokens = await get_stored_tokens(redis_client)
        if not tokens:
            return RevokeTokenResponse(success=True, message="No tokens to revoke")

        # Revoke refresh token with QuickBooks
        revoke_data = {"token": tokens["refresh_token"]}

        headers = {
            "Accept": "application/json",
            "Content-Type": "application/x-www-form-urlencoded",
        }

        try:
            response = await http_client.post(
                QB_REVOKE_URL,
                data=revoke_data,
                headers=headers,
                auth=(settings.quickbooks.client_id, settings.quickbooks.client_secret),
            )

            if response.status_code not in [
                200,
                400,
            ]:  # 400 might indicate already revoked
                logger.warning(
                    f"Token revocation returned status {response.status_code}: {response.text}"
                )

        except Exception as e:
            logger.warning(f"Failed to revoke token with QuickBooks: {e}")

        # Delete tokens from local storage regardless of QuickBooks response
        await delete_stored_tokens(redis_client)

        logger.info("Successfully revoked QuickBooks tokens")

        return RevokeTokenResponse(success=True, message="Tokens revoked successfully")

    except Exception as e:
        logger.error(f"Token revocation failed: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Token revocation failed: {str(e)}",
        )


@router.get(
    "/status",
    response_model=OAuthStatusResponse,
    summary="Check QuickBooks OAuth status",
)
async def oauth_status(redis_client=Depends(get_redis_client_dep)):
    """
    Check the current QuickBooks OAuth status.

    This endpoint provides information about the current authentication status,
    token expiration, and whether a refresh is needed.

    Returns:
        OAuthStatusResponse: Current OAuth status information
    """
    try:
        # Get stored tokens
        tokens = await get_stored_tokens(redis_client)

        if not tokens:
            return OAuthStatusResponse(authenticated=False, needs_refresh=False)

        # Calculate token status
        expires_at = tokens.get("expires_at")
        expires_in = None
        needs_refresh = False

        if expires_at:
            now = datetime.now(timezone.utc)
            if expires_at > now:
                expires_in = int((expires_at - now).total_seconds())
                threshold = timedelta(
                    minutes=settings.quickbooks.refresh_threshold_minutes
                )
                needs_refresh = now >= (expires_at - threshold)
            else:
                expires_in = 0
                needs_refresh = True

        return OAuthStatusResponse(
            authenticated=True,
            company_id=tokens.get("company_id"),
            token_expires_at=expires_at,
            token_expires_in=expires_in,
            needs_refresh=needs_refresh,
            scope=tokens.get("scope"),
        )

    except Exception as e:
        logger.error(f"OAuth status check failed: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to check OAuth status: {str(e)}",
        )


# Health check endpoints for QuickBooks OAuth
@router.get("/health", summary="QuickBooks OAuth health check")
async def oauth_health(redis_client=Depends(get_redis_client_dep)):
    """
    Health check for QuickBooks OAuth system.

    This endpoint checks the health of the OAuth system including
    token storage, configuration, and connectivity.

    Returns:
        Dict: Health status information
    """
    try:
        health_status = {"status": "healthy", "timestamp": time.time(), "checks": {}}

        # Check configuration
        config_ok = bool(
            settings.quickbooks.client_id and settings.quickbooks.client_secret
        )
        health_status["checks"]["configuration"] = {
            "status": "healthy" if config_ok else "unhealthy",
            "configured": config_ok,
        }

        # Check Redis connectivity
        try:
            redis_client.ping()
            health_status["checks"]["redis"] = {"status": "healthy", "connected": True}
        except Exception as e:
            health_status["checks"]["redis"] = {
                "status": "unhealthy",
                "connected": False,
                "error": str(e),
            }
            health_status["status"] = "degraded"

        # Check token status
        tokens = await get_stored_tokens(redis_client)
        if tokens:
            expired = await is_token_expired(redis_client)
            needs_refresh = await needs_token_refresh(redis_client)

            health_status["checks"]["tokens"] = {
                "status": "healthy" if not expired else "degraded",
                "present": True,
                "expired": expired,
                "needs_refresh": needs_refresh,
                "company_id": tokens.get("company_id"),
            }
        else:
            health_status["checks"]["tokens"] = {"status": "healthy", "present": False}

        # Determine overall status
        if any(
            check["status"] == "unhealthy" for check in health_status["checks"].values()
        ):
            health_status["status"] = "unhealthy"
        elif any(
            check["status"] == "degraded" for check in health_status["checks"].values()
        ):
            health_status["status"] = "degraded"

        return health_status

    except Exception as e:
        logger.error(f"OAuth health check failed: {e}")
        return {"status": "unhealthy", "timestamp": time.time(), "error": str(e)}
