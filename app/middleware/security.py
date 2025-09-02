"""
Security middleware module - Extracted from main.py God Object
Handles security headers and database health checks
"""

import time

import structlog
from fastapi import Request, status
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from app.config.settings import settings

logger = structlog.get_logger(__name__)


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """Middleware to add comprehensive security headers"""

    async def dispatch(self, request: Request, call_next):
        response = await call_next(request)

        # Basic security headers
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["X-XSS-Protection"] = "1; mode=block"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"

        # Production-specific security headers
        if settings.is_production():
            response.headers["Strict-Transport-Security"] = (
                "max-age=63072000; includeSubDomains; preload"  # 2 years
            )
            # Remove server information
            response.headers.pop("Server", None)

        # HSTS for all HTTPS connections
        if request.url.scheme == "https":
            response.headers["Strict-Transport-Security"] = (
                "max-age=31536000; includeSubDomains"
            )

        # Additional security headers
        response.headers["X-Permitted-Cross-Domain-Policies"] = "none"
        response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate"
        response.headers["Pragma"] = "no-cache"
        response.headers["Expires"] = "0"

        return response


class DatabaseHealthMiddleware(BaseHTTPMiddleware):
    """Middleware to check database health before processing requests"""

    def __init__(self, app, app_state: dict = None):
        super().__init__(app)
        self.app_state = app_state or {}

    async def dispatch(self, request: Request, call_next):
        # Skip health check endpoints to avoid circular dependency
        skip_paths = {
            "/health",
            "/metrics",
            "/docs",
            "/openapi.json",
            "/redoc",
            "/favicon.ico",
        }

        if any(request.url.path.startswith(path) for path in skip_paths):
            return await call_next(request)

        # Check if system is healthy
        if not self.app_state.get("healthy", False):
            logger.warning(
                "Request rejected due to unhealthy system state",
                path=request.url.path,
                method=request.method,
                client_ip=request.client.host if request.client else "unknown",
            )

            return JSONResponse(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                content={
                    "error": "Service temporarily unavailable",
                    "detail": "System is not healthy",
                    "timestamp": time.time(),
                    "retry_after": 30,  # Suggest retry after 30 seconds
                },
                headers={"Retry-After": "30"},
            )

        return await call_next(request)


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Enhanced rate limiting middleware"""

    def __init__(self, app, rate_limiter=None):
        super().__init__(app)
        self.rate_limiter = rate_limiter

    async def dispatch(self, request: Request, call_next):
        if not self.rate_limiter:
            return await call_next(request)

        # Apply rate limiting
        try:
            # Get client identifier (IP + User-Agent for better identification)
            client_id = self._get_client_id(request)

            # Check rate limit
            if not await self._check_rate_limit(client_id, request):
                logger.warning(
                    "Rate limit exceeded",
                    client_id=client_id,
                    path=request.url.path,
                    method=request.method,
                )

                return JSONResponse(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    content={
                        "error": "Rate limit exceeded",
                        "detail": "Too many requests",
                        "timestamp": time.time(),
                        "retry_after": 60,
                    },
                    headers={
                        "Retry-After": "60",
                        "X-RateLimit-Limit": "100",
                        "X-RateLimit-Remaining": "0",
                        "X-RateLimit-Reset": str(int(time.time()) + 60),
                    },
                )

        except Exception as e:
            logger.error(f"Rate limiting error: {e}")
            # Fail open - allow request if rate limiting fails

        return await call_next(request)

    def _get_client_id(self, request: Request) -> str:
        """Get unique client identifier"""
        ip = request.client.host if request.client else "unknown"
        user_agent = request.headers.get("user-agent", "")[:100]  # Truncate for safety
        return f"{ip}:{hash(user_agent)}"

    async def _check_rate_limit(self, client_id: str, request: Request) -> bool:
        """Check if request is within rate limits"""
        # This would integrate with Redis or in-memory rate limiter
        # For now, just return True (no limiting)
        return True
