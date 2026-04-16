"""
Session management for Trade Opportunities API.

Provides in-memory session tracking with automatic expiry.
Each session stores request history and cached analysis results.
"""

import asyncio
import secrets
import time
from typing import Any, Dict, List, Optional

from app.config import get_settings
from app.utils.logger import get_logger

logger = get_logger(__name__)
settings = get_settings()


class SessionManager:
    """
    In-memory session store with TTL-based expiry.

    Sessions track:
      - User identity
      - Request history (timestamps + sectors)
      - Per-session cache for analysis results
      - Creation and last-access timestamps
    """

    def __init__(self) -> None:
        self._sessions: Dict[str, Dict[str, Any]] = {}
        self._cleanup_task: Optional[asyncio.Task] = None

    def create_session(self, user_id: str) -> str:
        """
        Create a new session for a user.

        Args:
            user_id: Username or guest identifier.

        Returns:
            Generated session ID.
        """
        session_id = secrets.token_urlsafe(24)
        now = time.time()
        self._sessions[session_id] = {
            "user_id": user_id,
            "created_at": now,
            "last_access": now,
            "requests": [],
            "cache": {},
        }
        logger.info("Session created: %s for user %s", session_id[:8], user_id)
        return session_id

    def get_session(self, session_id: str) -> Optional[Dict[str, Any]]:
        """
        Retrieve a session by ID, updating last_access.

        Returns None if session doesn't exist or has expired.
        """
        session = self._sessions.get(session_id)
        if session is None:
            return None

        # Check expiry
        expiry_seconds = settings.SESSION_EXPIRY_MINUTES * 60
        if time.time() - session["last_access"] > expiry_seconds:
            self._sessions.pop(session_id, None)
            logger.info("Session expired: %s", session_id[:8])
            return None

        session["last_access"] = time.time()
        return session

    def record_request(
        self,
        session_id: str,
        sector: str,
        endpoint: str,
    ) -> None:
        """Record a request in the session's history."""
        session = self.get_session(session_id)
        if session is None:
            return
        session["requests"].append({
            "sector": sector,
            "endpoint": endpoint,
            "timestamp": time.time(),
        })

    def get_or_create_session(self, user_id: str, session_id: Optional[str] = None) -> str:
        """
        Return existing session if valid, otherwise create a new one.

        Args:
            user_id: Username or guest identifier.
            session_id: Optional existing session ID to resume.

        Returns:
            Valid session ID.
        """
        if session_id:
            session = self.get_session(session_id)
            if session is not None:
                return session_id

        return self.create_session(user_id)

    def set_cache(self, session_id: str, key: str, value: Any) -> None:
        """Store a value in the session's local cache."""
        session = self.get_session(session_id)
        if session:
            session["cache"][key] = {
                "value": value,
                "cached_at": time.time(),
            }

    def get_cache(self, session_id: str, key: str) -> Optional[Any]:
        """Retrieve a cached value from the session."""
        session = self.get_session(session_id)
        if session and key in session.get("cache", {}):
            return session["cache"][key]["value"]
        return None

    def cleanup_expired(self) -> int:
        """
        Remove all expired sessions.

        Returns:
            Number of sessions removed.
        """
        now = time.time()
        expiry_seconds = settings.SESSION_EXPIRY_MINUTES * 60
        expired_keys = [
            sid
            for sid, s in self._sessions.items()
            if now - s["last_access"] > expiry_seconds
        ]
        for sid in expired_keys:
            self._sessions.pop(sid, None)

        if expired_keys:
            logger.info("Cleaned up %d expired sessions.", len(expired_keys))
        return len(expired_keys)

    async def start_cleanup_loop(self, interval_seconds: int = 300) -> None:
        """Start a background task to periodically clean expired sessions."""
        async def _loop() -> None:
            while True:
                await asyncio.sleep(interval_seconds)
                self.cleanup_expired()

        self._cleanup_task = asyncio.create_task(_loop())
        logger.info("Session cleanup loop started (every %ds).", interval_seconds)

    def stop_cleanup_loop(self) -> None:
        """Cancel the background cleanup task."""
        if self._cleanup_task and not self._cleanup_task.done():
            self._cleanup_task.cancel()
            logger.info("Session cleanup loop stopped.")

    @property
    def active_count(self) -> int:
        """Return the number of active (non-expired) sessions."""
        return len(self._sessions)

    def get_stats(self) -> Dict[str, Any]:
        """Return session store statistics."""
        return {
            "active_sessions": self.active_count,
            "expiry_minutes": settings.SESSION_EXPIRY_MINUTES,
        }
