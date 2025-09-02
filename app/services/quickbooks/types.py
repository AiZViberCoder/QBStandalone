from datetime import datetime, timedelta
from enum import Enum
from typing import Any, Dict, List, Optional
from urllib.parse import urlparse

from pydantic import BaseModel, Field, validator


class QuickBooksEnvironment(str, Enum):
    """QuickBooks environment types"""

    SANDBOX = "sandbox"
    PRODUCTION = "production"


class OAuthScope(str, Enum):
    """QuickBooks OAuth scopes"""

    ACCOUNTING = "com.intuit.quickbooks.accounting"
    PAYMENTS = "com.intuit.quickbooks.payment"


class TokenType(str, Enum):
    """OAuth token types"""

    BEARER = "Bearer"
    REFRESH = "refresh_token"


class QuickBooksToken(BaseModel):
    """QuickBooks OAuth token model"""

    access_token: str = Field(..., description="OAuth access token")
    refresh_token: str = Field(..., description="OAuth refresh token")
    expires_at: datetime = Field(..., description="Token expiration timestamp")
    token_type: TokenType = Field(default=TokenType.BEARER, description="Token type")
    scope: str = Field(..., description="OAuth scope")
    realm_id: str = Field(..., description="QuickBooks company/realm ID")
    created_at: datetime = Field(
        default_factory=datetime.utcnow, description="Token creation timestamp"
    )

    @validator("expires_at")
    def validate_expires_at(cls, v):
        """Ensure expiration is in the future"""
        if v <= datetime.utcnow():
            raise ValueError("Token expiration must be in the future")
        return v

    @validator("realm_id")
    def validate_realm_id(cls, v):
        """Validate realm ID format"""
        if not v or not v.strip():
            raise ValueError("Realm ID cannot be empty")
        return v.strip()

    def is_expired(self) -> bool:
        """Check if token is expired"""
        return datetime.utcnow() >= self.expires_at

    def needs_refresh(self, threshold_minutes: int = 10) -> bool:
        """Check if token needs refresh within threshold"""
        threshold = datetime.utcnow() + timedelta(minutes=threshold_minutes)
        return threshold >= self.expires_at

    def time_until_expiry(self) -> timedelta:
        """Get time remaining until token expires"""
        return self.expires_at - datetime.utcnow()

    def to_redis_dict(self) -> Dict[str, str]:
        """Convert to Redis-compatible dictionary"""
        return {
            "access_token": self.access_token,
            "refresh_token": self.refresh_token,
            "expires_at": self.expires_at.isoformat(),
            "token_type": self.token_type.value,
            "scope": self.scope,
            "realm_id": self.realm_id,
            "created_at": self.created_at.isoformat(),
        }

    @classmethod
    def from_redis_dict(cls, data: Dict[str, str]) -> "QuickBooksToken":
        """Create instance from Redis dictionary"""
        return cls(
            access_token=data["access_token"],
            refresh_token=data["refresh_token"],
            expires_at=datetime.fromisoformat(data["expires_at"]),
            token_type=TokenType(data["token_type"]),
            scope=data["scope"],
            realm_id=data["realm_id"],
            created_at=datetime.fromisoformat(
                data.get("created_at", datetime.utcnow().isoformat())
            ),
        )


class TokenResponse(BaseModel):
    """OAuth token exchange response model"""

    access_token: str = Field(..., description="OAuth access token")
    refresh_token: str = Field(..., description="OAuth refresh token")
    token_type: str = Field(default="Bearer", description="Token type")
    expires_in: int = Field(..., description="Token expiration in seconds")
    scope: str = Field(..., description="OAuth scope")
    realm_id: str = Field(
        ..., description="QuickBooks company/realm ID", alias="realmId"
    )

    @validator("expires_in")
    def validate_expires_in(cls, v):
        """Ensure expires_in is positive"""
        if v <= 0:
            raise ValueError("Token expiration must be positive")
        return v

    def to_quickbooks_token(self) -> QuickBooksToken:
        """Convert to QuickBooksToken model"""
        expires_at = datetime.utcnow() + timedelta(seconds=self.expires_in)
        return QuickBooksToken(
            access_token=self.access_token,
            refresh_token=self.refresh_token,
            expires_at=expires_at,
            token_type=TokenType.BEARER,
            scope=self.scope,
            realm_id=self.realm_id,
        )


class AuthorizationRequest(BaseModel):
    """OAuth authorization request parameters"""

    client_id: str = Field(..., description="QuickBooks client ID")
    scope: OAuthScope = Field(default=OAuthScope.ACCOUNTING, description="OAuth scope")
    redirect_uri: str = Field(..., description="OAuth redirect URI")
    response_type: str = Field(default="code", description="OAuth response type")
    access_type: str = Field(default="offline", description="OAuth access type")
    state: str = Field(..., description="CSRF protection state parameter")

    @validator("redirect_uri")
    def validate_redirect_uri(cls, v):
        """Validate redirect URI format"""
        try:
            parsed = urlparse(v)
            if not parsed.scheme or not parsed.netloc:
                raise ValueError("Invalid redirect URI format")
            return v
        except Exception:
            raise ValueError("Invalid redirect URI format")

    @validator("state")
    def validate_state(cls, v):
        """Validate state parameter"""
        if not v or len(v) < 8:
            raise ValueError("State parameter must be at least 8 characters")
        return v

    def to_query_params(self) -> Dict[str, str]:
        """Convert to query parameters for authorization URL"""
        return {
            "client_id": self.client_id,
            "scope": self.scope.value,
            "redirect_uri": self.redirect_uri,
            "response_type": self.response_type,
            "access_type": self.access_type,
            "state": self.state,
        }


class TokenRefreshRequest(BaseModel):
    """Token refresh request parameters"""

    grant_type: str = Field(default="refresh_token", description="OAuth grant type")
    refresh_token: str = Field(..., description="Refresh token")

    @validator("refresh_token")
    def validate_refresh_token(cls, v):
        """Validate refresh token"""
        if not v or not v.strip():
            raise ValueError("Refresh token cannot be empty")
        return v.strip()


class QuickBooksAPIResponse(BaseModel):
    """Base model for QuickBooks API responses"""

    query_response: Optional[Dict[str, Any]] = Field(None, alias="QueryResponse")
    fault: Optional[Dict[str, Any]] = Field(None, description="Error information")
    time: Optional[str] = Field(None, description="Response timestamp")

    @validator("fault")
    def validate_fault(cls, v):
        """Validate fault structure"""
        if v and not isinstance(v, dict):
            raise ValueError("Fault must be a dictionary")
        return v

    def has_error(self) -> bool:
        """Check if response contains an error"""
        return self.fault is not None

    def get_error_message(self) -> Optional[str]:
        """Extract error message from fault"""
        if not self.fault:
            return None

        error = self.fault.get("Error", [])
        if isinstance(error, list) and error:
            return error[0].get("Detail", "Unknown error")
        elif isinstance(error, dict):
            return error.get("Detail", "Unknown error")

        return "Unknown error"

    def get_error_code(self) -> Optional[str]:
        """Extract error code from fault"""
        if not self.fault:
            return None

        error = self.fault.get("Error", [])
        if isinstance(error, list) and error:
            return error[0].get("code", "UNKNOWN")
        elif isinstance(error, dict):
            return error.get("code", "UNKNOWN")

        return "UNKNOWN"


class QuickBooksError(BaseModel):
    """QuickBooks error response model"""

    code: str = Field(..., description="Error code")
    detail: str = Field(..., description="Error detail message")
    element: Optional[str] = Field(None, description="Element that caused the error")

    @classmethod
    def from_fault(cls, fault: Dict[str, Any]) -> List["QuickBooksError"]:
        """Create error instances from fault dictionary"""
        errors = []
        error_data = fault.get("Error", [])

        if isinstance(error_data, list):
            for error in error_data:
                errors.append(
                    cls(
                        code=error.get("code", "UNKNOWN"),
                        detail=error.get("Detail", "Unknown error"),
                        element=error.get("element"),
                    )
                )
        elif isinstance(error_data, dict):
            errors.append(
                cls(
                    code=error_data.get("code", "UNKNOWN"),
                    detail=error_data.get("Detail", "Unknown error"),
                    element=error_data.get("element"),
                )
            )

        return errors


class CompanyInfo(BaseModel):
    """QuickBooks company/realm information"""

    id: str = Field(..., description="Company ID (realm ID)")
    name: str = Field(..., description="Company name")
    legal_name: Optional[str] = Field(None, description="Legal company name")
    address: Optional[Dict[str, Any]] = Field(None, description="Company address")
    phone: Optional[str] = Field(None, description="Company phone number")
    email: Optional[str] = Field(None, description="Company email")
    website: Optional[str] = Field(None, description="Company website")
    fiscal_year_start: Optional[str] = Field(
        None, description="Fiscal year start month"
    )
    country: Optional[str] = Field(None, description="Company country")
    currency: Optional[str] = Field(None, description="Base currency")
    created_time: Optional[datetime] = Field(None, description="Company creation time")
    last_updated_time: Optional[datetime] = Field(None, description="Last update time")

    @validator("website")
    def validate_website(cls, v):
        """Validate website URL"""
        if v:
            try:
                parsed = urlparse(v)
                if not parsed.scheme:
                    v = f"https://{v}"
                return v
            except Exception as e:
                raise ValueError("Invalid website URL") from e
        return v

    @classmethod
    def from_qb_response(cls, data: Dict[str, Any]) -> "CompanyInfo":
        """Create instance from QuickBooks API response"""
        return cls(
            id=data.get("Id", ""),
            name=data.get("Name", ""),
            legal_name=data.get("LegalName"),
            address=data.get("Address"),
            phone=data.get("PrimaryPhone", {}).get("FreeFormNumber"),
            email=data.get("Email", {}).get("Address"),
            website=data.get("WebAddr", {}).get("URI"),
            fiscal_year_start=data.get("FiscalYearStartMonth"),
            country=data.get("Country"),
            currency=data.get("Currency"),
            created_time=cls._parse_qb_datetime(
                data.get("MetaData", {}).get("CreateTime")
            ),
            last_updated_time=cls._parse_qb_datetime(
                data.get("MetaData", {}).get("LastUpdatedTime")
            ),
        )

    @staticmethod
    def _parse_qb_datetime(dt_str: Optional[str]) -> Optional[datetime]:
        """Parse QuickBooks datetime string"""
        if not dt_str:
            return None
        try:
            return datetime.fromisoformat(dt_str.replace("Z", "+00:00"))
        except Exception:
            return None


class OAuthConfig(BaseModel):
    """OAuth configuration model"""

    client_id: str = Field(..., description="QuickBooks client ID")
    client_secret: str = Field(..., description="QuickBooks client secret")
    redirect_uri: str = Field(..., description="OAuth redirect URI")
    environment: QuickBooksEnvironment = Field(
        default=QuickBooksEnvironment.SANDBOX, description="QB environment"
    )
    scope: OAuthScope = Field(default=OAuthScope.ACCOUNTING, description="OAuth scope")
    base_url: str = Field(..., description="QuickBooks API base URL")
    discovery_document_url: str = Field(..., description="OAuth discovery document URL")
    state_ttl: int = Field(default=600, description="State parameter TTL in seconds")
    token_encryption_enabled: bool = Field(
        default=True, description="Enable token encryption"
    )
    auto_refresh_enabled: bool = Field(
        default=True, description="Enable automatic token refresh"
    )
    refresh_threshold_minutes: int = Field(
        default=10, description="Token refresh threshold in minutes"
    )
    access_token_ttl: int = Field(
        default=3600, description="Access token TTL in seconds"
    )
    refresh_token_ttl: int = Field(
        default=8726400, description="Refresh token TTL in seconds"
    )
    max_retry_attempts: int = Field(default=3, description="Maximum retry attempts")
    retry_delay: int = Field(default=5, description="Retry delay in seconds")

    @validator("redirect_uri")
    def validate_redirect_uri(cls, v):
        """Validate redirect URI"""
        try:
            parsed = urlparse(v)
            if not parsed.scheme or not parsed.netloc:
                raise ValueError("Invalid redirect URI format")
            return v
        except Exception as e:
            raise ValueError("Invalid redirect URI format") from e

    @validator("base_url")
    def validate_base_url(cls, v):
        """Validate base URL"""
        try:
            parsed = urlparse(v)
            if not parsed.scheme or not parsed.netloc:
                raise ValueError("Invalid base URL format")
            return v
        except Exception:
            raise ValueError("Invalid base URL format")

    @classmethod
    def from_settings(cls, settings_dict: Dict[str, Any]) -> "OAuthConfig":
        """Create instance from settings dictionary"""
        return cls(
            client_id=settings_dict["client_id"],
            client_secret=settings_dict["client_secret"],
            redirect_uri=settings_dict["redirect_uri"],
            environment=QuickBooksEnvironment(settings_dict["environment"]),
            scope=OAuthScope(settings_dict["scope"]),
            base_url=settings_dict["base_url"],
            discovery_document_url=settings_dict["discovery_document_url"],
            state_ttl=settings_dict["state_ttl"],
            token_encryption_enabled=settings_dict["token_encryption_enabled"],
            auto_refresh_enabled=settings_dict["auto_refresh_enabled"],
            refresh_threshold_minutes=settings_dict["refresh_threshold_minutes"],
            access_token_ttl=settings_dict["access_token_ttl"],
            refresh_token_ttl=settings_dict["refresh_token_ttl"],
            max_retry_attempts=settings_dict["max_retry_attempts"],
            retry_delay=settings_dict["retry_delay"],
        )


class RateLimitConfig(BaseModel):
    """Rate limiting configuration model"""

    requests_per_minute: int = Field(
        default=100, description="Requests per minute limit"
    )
    rate_limit_window: int = Field(
        default=60, description="Rate limit window in seconds"
    )
    rate_limit_burst: int = Field(default=10, description="Burst allowance")
    rate_limit_storage: str = Field(
        default="redis", description="Rate limit storage backend"
    )
    request_timeout: int = Field(default=30, description="Request timeout in seconds")

    @validator("requests_per_minute")
    def validate_requests_per_minute(cls, v):
        """Validate requests per minute"""
        if v <= 0:
            raise ValueError("Requests per minute must be positive")
        return v

    @validator("rate_limit_window")
    def validate_rate_limit_window(cls, v):
        """Validate rate limit window"""
        if v <= 0:
            raise ValueError("Rate limit window must be positive")
        return v

    @validator("rate_limit_burst")
    def validate_rate_limit_burst(cls, v):
        """Validate rate limit burst"""
        if v < 0:
            raise ValueError("Rate limit burst cannot be negative")
        return v

    @classmethod
    def from_settings(cls, settings_dict: Dict[str, Any]) -> "RateLimitConfig":
        """Create instance from settings dictionary"""
        return cls(
            requests_per_minute=settings_dict["requests_per_minute"],
            rate_limit_window=settings_dict["rate_limit_window"],
            rate_limit_burst=settings_dict["rate_limit_burst"],
            rate_limit_storage=settings_dict["rate_limit_storage"],
            request_timeout=settings_dict["request_timeout"],
        )


class OAuthState(BaseModel):
    """OAuth state parameter model for CSRF protection"""

    value: str = Field(..., description="State parameter value")
    created_at: datetime = Field(
        default_factory=datetime.utcnow, description="State creation time"
    )
    expires_at: datetime = Field(..., description="State expiration time")

    @validator("value")
    def validate_value(cls, v):
        """Validate state value"""
        if not v or len(v) < 8:
            raise ValueError("State value must be at least 8 characters")
        return v

    @validator("expires_at")
    def validate_expires_at(cls, v):
        """Ensure expiration is in the future"""
        if v <= datetime.utcnow():
            raise ValueError("State expiration must be in the future")
        return v

    def is_expired(self) -> bool:
        """Check if state is expired"""
        return datetime.utcnow() >= self.expires_at

    @classmethod
    def create(cls, value: str, ttl_seconds: int = 600) -> "OAuthState":
        """Create new state with TTL"""
        expires_at = datetime.utcnow() + timedelta(seconds=ttl_seconds)
        return cls(value=value, expires_at=expires_at)

    def to_redis_dict(self) -> Dict[str, str]:
        """Convert to Redis-compatible dictionary"""
        return {
            "value": self.value,
            "created_at": self.created_at.isoformat(),
            "expires_at": self.expires_at.isoformat(),
        }

    @classmethod
    def from_redis_dict(cls, data: Dict[str, str]) -> "OAuthState":
        """Create instance from Redis dictionary"""
        return cls(
            value=data["value"],
            created_at=datetime.fromisoformat(data["created_at"]),
            expires_at=datetime.fromisoformat(data["expires_at"]),
        )


class QuickBooksHealthStatus(BaseModel):
    """QuickBooks service health status model"""

    token_valid: bool = Field(..., description="Whether QB token is valid")
    api_accessible: bool = Field(..., description="Whether QB API is accessible")
    rate_limit_ok: bool = Field(..., description="Whether rate limit is OK")
    last_successful_request: Optional[datetime] = Field(
        None, description="Last successful API request"
    )
    last_token_refresh: Optional[datetime] = Field(
        None, description="Last token refresh"
    )
    error_count: int = Field(default=0, description="Recent error count")
    rate_limit_remaining: Optional[int] = Field(
        None, description="Remaining rate limit quota"
    )

    def is_healthy(self) -> bool:
        """Check if QuickBooks service is healthy"""
        return self.token_valid and self.api_accessible and self.rate_limit_ok

    def get_status_summary(self) -> str:
        """Get human-readable status summary"""
        if self.is_healthy():
            return "Healthy"

        issues = []
        if not self.token_valid:
            issues.append("Invalid token")
        if not self.api_accessible:
            issues.append("API inaccessible")
        if not self.rate_limit_ok:
            issues.append("Rate limit exceeded")

        return f"Unhealthy: {', '.join(issues)}"
