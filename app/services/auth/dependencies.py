"""
Authentication dependencies for FastAPI
"""

from typing import Optional

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.models.auth import UserInfo
from app.services.auth.auth_service import auth_service

# HTTP Bearer token scheme
security = HTTPBearer()


def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security),
) -> UserInfo:
    """
    Dependency to get current authenticated user from JWT token
    """
    token = credentials.credentials
    payload = auth_service.verify_token(token, "access")

    user = UserInfo(
        username=payload["username"],
        role=payload.get("role", "user"),
        permissions=payload.get("permissions", []),
    )

    return user


def get_current_admin_user(
    current_user: UserInfo = Depends(get_current_user),
) -> UserInfo:
    """
    Dependency to ensure current user is an admin
    """
    if current_user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="Admin access required"
        )
    return current_user


def require_permission(required_permission: str):
    """
    Factory function to create permission-based dependencies
    """

    def permission_dependency(
        current_user: UserInfo = Depends(get_current_user),
    ) -> UserInfo:
        if required_permission not in current_user.permissions:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Permission '{required_permission}' required",
            )
        return current_user

    return permission_dependency


def get_optional_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(
        HTTPBearer(auto_error=False)
    ),
) -> Optional[UserInfo]:
    """
    Optional dependency to get current user (doesn't raise error if not authenticated)
    """
    if not credentials:
        return None

    try:
        token = credentials.credentials
        payload = auth_service.verify_token(token, "access")

        user = UserInfo(
            username=payload["username"],
            role=payload.get("role", "user"),
            permissions=payload.get("permissions", []),
        )

        return user
    except HTTPException:
        return None


# Permission-specific dependencies
require_read_permission = require_permission("read")
require_write_permission = require_permission("write")
require_delete_permission = require_permission("delete")
require_admin_permission = require_permission("admin")
