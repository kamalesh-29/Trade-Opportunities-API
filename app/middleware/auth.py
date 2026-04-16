"""
Authentication middleware for Trade Opportunities API.

Implements a hybrid auth system:
  - API key-based authentication (primary)
  - Optional JWT token authentication
  - Guest access with stricter rate limits

API keys are stored in-memory for simplicity.
"""

import hashlib
import secrets
import time
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import APIKeyHeader

from app.config import get_settings
from app.utils.logger import get_logger

logger = get_logger(__name__)
settings = get_settings()

# ── In-memory user & key stores ──────────────────────────────────────────────
# { api_key_hash: { "username": str, "created_at": float, "role": str } }
_api_keys: Dict[str, Dict[str, Any]] = {}

# { username: { "password_hash": str, "api_key": str, "created_at": float } }
_users: Dict[str, Dict[str, Any]] = {}

# Security header
api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)


def _hash(value: str) -> str:
    """Create a SHA-256 hash of a string."""
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _hash_password(password: str) -> str:
    """Hash a password with a static salt (demo only — use bcrypt in prod)."""
    return hashlib.sha256(
        (password + settings.SECRET_KEY).encode("utf-8")
    ).hexdigest()


def register_user(username: str, password: str) -> str:
    """
    Register a new user and return their API key.

    Args:
        username: Unique username.
        password: Raw password.

    Returns:
        Generated API key string.

    Raises:
        ValueError: If the username is already taken.
    """
    if username in _users:
        raise ValueError(f"Username '{username}' is already registered.")

    api_key = secrets.token_urlsafe(settings.API_KEY_LENGTH)
    key_hash = _hash(api_key)
    password_hash = _hash_password(password)

    _users[username] = {
        "password_hash": password_hash,
        "api_key": api_key,
        "created_at": time.time(),
    }
    _api_keys[key_hash] = {
        "username": username,
        "created_at": time.time(),
        "role": "user",
    }

    logger.info("User registered: %s", username)
    return api_key


def login_user(username: str, password: str) -> str:
    """
    Authenticate a user and return their API key.

    Args:
        username: Registered username.
        password: Raw password.

    Returns:
        The user's API key.

    Raises:
        ValueError: If credentials are invalid.
    """
    user = _users.get(username)
    if not user:
        raise ValueError("Invalid username or password.")

    if user["password_hash"] != _hash_password(password):
        raise ValueError("Invalid username or password.")

    logger.info("User logged in: %s", username)
    return user["api_key"]


def validate_api_key(api_key: str) -> Optional[Dict[str, Any]]:
    """
    Validate an API key and return user info if valid.

    Args:
        api_key: Raw API key string.

    Returns:
        User info dict or None if invalid.
    """
    key_hash = _hash(api_key)
    return _api_keys.get(key_hash)


async def get_current_user(
    request: Request,
    api_key: Optional[str] = Depends(api_key_header),
) -> Dict[str, Any]:
    """
    FastAPI dependency that extracts and validates the current user.

    Supports three modes:
      1. Valid API key → authenticated user
      2. No API key → guest user (tracked by IP)
      3. Invalid API key → 401 Unauthorized

    The user info dict is attached to request.state for downstream use.
    """
    if api_key:
        user_info = validate_api_key(api_key)
        if not user_info:
            logger.warning("Invalid API key attempt from %s", request.client.host)
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid API key. Register at POST /auth/register to get one.",
            )
        user_info = {**user_info, "auth_type": "api_key"}
    else:
        # Guest access — tracked by IP
        user_info = {
            "username": f"guest_{request.client.host}",
            "role": "guest",
            "auth_type": "guest",
        }

    request.state.user = user_info
    return user_info


def get_user_identifier(request: Request) -> str:
    """
    Return a unique identifier for rate limiting.

    Uses the authenticated username or falls back to client IP.
    """
    user = getattr(request.state, "user", None)
    if user and user.get("auth_type") == "api_key":
        return f"user:{user['username']}"
    return f"ip:{request.client.host}"


def seed_demo_user() -> str:
    """
    Create a demo user for quick testing. Returns the API key.

    Only creates if the 'demo' user doesn't already exist.
    """
    if "demo" not in _users:
        api_key = register_user("demo", "demo123")
        logger.info("Demo user seeded. API key: %s", api_key)
        return api_key
    return _users["demo"]["api_key"]
