"""
Authentication models
"""

from typing import List, Optional

from pydantic import BaseModel, Field


class LoginRequest(BaseModel):
    """Login request model"""

    username: str = Field(..., min_length=3, max_length=50)
    password: str = Field(..., min_length=6, max_length=100)


class LoginResponse(BaseModel):
    """Login response model"""

    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int  # seconds
    user: "UserInfo"


class UserInfo(BaseModel):
    """User information model"""

    username: str
    role: str
    permissions: List[str]


class TokenRefreshRequest(BaseModel):
    """Token refresh request model"""

    refresh_token: str


class TokenRefreshResponse(BaseModel):
    """Token refresh response model"""

    access_token: str
    token_type: str = "bearer"
    expires_in: int  # seconds


class PasswordChangeRequest(BaseModel):
    """Password change request model"""

    current_password: str = Field(..., min_length=6, max_length=100)
    new_password: str = Field(..., min_length=8, max_length=100)


class ApiKeyResponse(BaseModel):
    """API key generation response"""

    api_key: str
    created_at: str
    expires_at: Optional[str] = None


class AuthStatus(BaseModel):
    """Authentication status model"""

    authenticated: bool
    user: Optional[UserInfo] = None
    expires_at: Optional[str] = None


# Update forward references
LoginResponse.model_rebuild()
