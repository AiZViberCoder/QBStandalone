"""
Authentication service for admin users
"""

import secrets
from datetime import datetime, timedelta, timezone
from typing import Optional

import bcrypt
import jwt
from fastapi import HTTPException, status

from app.config.settings import settings


class AuthService:
    """Service for handling authentication and authorization"""

    def __init__(self):
        self.security_settings = settings.security
        self.app_settings = settings.app

    def hash_password(self, password: str) -> str:
        """Hash a password using bcrypt"""
        password_bytes = password.encode("utf-8")
        salt = bcrypt.gensalt()
        hashed = bcrypt.hashpw(password_bytes, salt)
        return hashed.decode("utf-8")

    def verify_password(self, password: str, hashed_password: str) -> bool:
        """Verify a password against its hash"""
        password_bytes = password.encode("utf-8")
        hashed_bytes = hashed_password.encode("utf-8")
        return bcrypt.checkpw(password_bytes, hashed_bytes)

    def create_access_token(
        self, data: dict, expires_delta: Optional[timedelta] = None
    ) -> str:
        """Create a JWT access token"""
        to_encode = data.copy()
        if expires_delta:
            expire = datetime.now(timezone.utc) + expires_delta
        else:
            expire = datetime.now(timezone.utc) + timedelta(
                minutes=self.security_settings.access_token_expire_minutes
            )

        to_encode.update(
            {"exp": expire, "iat": datetime.now(timezone.utc), "type": "access"}
        )

        encoded_jwt = jwt.encode(
            to_encode,
            self.security_settings.secret_key,
            algorithm=self.security_settings.algorithm,
        )
        return encoded_jwt

    def create_refresh_token(self, data: dict) -> str:
        """Create a JWT refresh token"""
        to_encode = data.copy()
        expire = datetime.now(timezone.utc) + timedelta(
            days=self.security_settings.refresh_token_expire_days
        )

        to_encode.update(
            {"exp": expire, "iat": datetime.now(timezone.utc), "type": "refresh"}
        )

        encoded_jwt = jwt.encode(
            to_encode,
            self.security_settings.secret_key,
            algorithm=self.security_settings.algorithm,
        )
        return encoded_jwt

    def verify_token(self, token: str, token_type: str = "access") -> dict:
        """Verify and decode a JWT token"""
        try:
            payload = jwt.decode(
                token,
                self.security_settings.secret_key,
                algorithms=[self.security_settings.algorithm],
            )

            # Verify token type
            if payload.get("type") != token_type:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail=f"Invalid token type. Expected {token_type}",
                )

            return payload

        except jwt.ExpiredSignatureError:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED, detail="Token has expired"
            )
        except jwt.InvalidTokenError:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token"
            )

    def authenticate_admin(self, username: str, password: str) -> Optional[dict]:
        """Authenticate admin user - simple implementation for single admin"""
        # For now, use environment variables for admin credentials
        # In production, this should be stored in database with proper hashing
        admin_username = "admin"  # Could be from env
        admin_password_hash = (
            "$2b$12$EixZaYVK1fsbw1ZfbX3OXePaWxn96p36WQoeG6Lruj3vjPGga31lW"  # "secret"
        )

        if username != admin_username:
            return None

        # For demo purposes, let's create a simple hash check
        # In production, retrieve from secure storage
        if not self.verify_password(password, admin_password_hash):
            return None

        return {
            "username": admin_username,
            "role": "admin",
            "permissions": ["read", "write", "delete", "admin"],
        }

    def generate_secure_password(self, length: int = 16) -> str:
        """Generate a cryptographically secure password"""
        alphabet = (
            "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789!@#$%^&*"
        )
        return "".join(secrets.choice(alphabet) for _ in range(length))

    def generate_api_key(self) -> str:
        """Generate a secure API key"""
        return secrets.token_urlsafe(32)

    def create_session(self, username: str) -> dict:
        """Create a complete session with access and refresh tokens"""
        user_data = {
            "username": username,
            "role": "admin",
            "permissions": ["read", "write", "delete", "admin"],
        }

        access_token = self.create_access_token(user_data)
        refresh_token = self.create_refresh_token(user_data)

        return {
            "access_token": access_token,
            "refresh_token": refresh_token,
            "token_type": "bearer",
            "expires_in": self.security_settings.access_token_expire_minutes * 60,
        }

    def refresh_access_token(self, refresh_token: str) -> dict:
        """Create new access token from refresh token"""
        payload = self.verify_token(refresh_token, "refresh")

        user_data = {
            "username": payload["username"],
            "role": payload.get("role", "admin"),
            "permissions": payload.get(
                "permissions", ["read", "write", "delete", "admin"]
            ),
        }

        new_access_token = self.create_access_token(user_data)

        return {
            "access_token": new_access_token,
            "token_type": "bearer",
            "expires_in": self.security_settings.access_token_expire_minutes * 60,
        }


# Create singleton instance
auth_service = AuthService()
