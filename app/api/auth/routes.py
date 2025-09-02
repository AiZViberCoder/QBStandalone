"""
Authentication API routes
"""

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status

from app.models.auth import (
    ApiKeyResponse,
    AuthStatus,
    LoginRequest,
    LoginResponse,
    PasswordChangeRequest,
    TokenRefreshRequest,
    TokenRefreshResponse,
    UserInfo,
)
from app.services.auth.auth_service import auth_service
from app.services.auth.dependencies import get_current_admin_user, get_current_user

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/login", response_model=LoginResponse)
async def login(login_data: LoginRequest):
    """
    Authenticate user and return JWT tokens
    """
    user_info = auth_service.authenticate_admin(
        login_data.username, login_data.password
    )

    if not user_info:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password",
        )

    # Create session tokens
    session = auth_service.create_session(user_info["username"])

    # Create user info
    user = UserInfo(
        username=user_info["username"],
        role=user_info["role"],
        permissions=user_info["permissions"],
    )

    return LoginResponse(
        access_token=session["access_token"],
        refresh_token=session["refresh_token"],
        token_type=session["token_type"],
        expires_in=session["expires_in"],
        user=user,
    )


@router.post("/refresh", response_model=TokenRefreshResponse)
async def refresh_token(token_data: TokenRefreshRequest):
    """
    Refresh access token using refresh token
    """
    try:
        new_session = auth_service.refresh_access_token(token_data.refresh_token)

        return TokenRefreshResponse(
            access_token=new_session["access_token"],
            token_type=new_session["token_type"],
            expires_in=new_session["expires_in"],
        )
    except HTTPException:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired refresh token",
        )


@router.post("/logout")
async def logout(current_user: UserInfo = Depends(get_current_user)):
    """
    Logout user (client should discard tokens)
    """
    return {"message": "Successfully logged out"}


@router.get("/me", response_model=UserInfo)
async def get_current_user_info(current_user: UserInfo = Depends(get_current_user)):
    """
    Get current user information
    """
    return current_user


@router.get("/status", response_model=AuthStatus)
async def get_auth_status(current_user: UserInfo = Depends(get_current_user)):
    """
    Get authentication status
    """
    return AuthStatus(
        authenticated=True,
        user=current_user,
        expires_at=None,  # Could calculate from token if needed
    )


@router.post("/change-password")
async def change_password(
    password_data: PasswordChangeRequest,
    current_user: UserInfo = Depends(get_current_admin_user),
):
    """
    Change user password (admin only for now)
    """
    # For now, this is a placeholder
    # In a real system, you'd update the password in the database
    return {"message": "Password change functionality not implemented yet"}


@router.post("/generate-api-key", response_model=ApiKeyResponse)
async def generate_api_key(current_user: UserInfo = Depends(get_current_admin_user)):
    """
    Generate new API key (admin only)
    """
    api_key = auth_service.generate_api_key()

    return ApiKeyResponse(
        api_key=api_key, created_at=datetime.now(timezone.utc).isoformat()
    )


@router.get("/verify-token")
async def verify_token(current_user: UserInfo = Depends(get_current_user)):
    """
    Verify if current token is valid
    """
    return {"valid": True, "user": current_user.dict(), "message": "Token is valid"}
