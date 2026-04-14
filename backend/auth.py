"""
Authentication utilities for verifying Better Auth session tokens.

Since Better Auth manages its own tables (user, session, account, verification)
in the shared PostgreSQL database, we validate session tokens by querying the
session table directly. This avoids duplicating auth logic while keeping the
FastAPI backend secure.
"""
from datetime import datetime, timezone

from fastapi import HTTPException, Request, Depends
from sqlalchemy.orm import Session
from sqlalchemy import text

from database import get_db


def _validate_session_token(db: Session, token: str) -> str | None:
    """
    Validates a Better Auth session token against the database.
    Returns user_id if valid, None otherwise.
    """
    result = db.execute(
        text('SELECT "userId", "expiresAt" FROM "session" WHERE "token" = :token'),
        {"token": token}
    ).fetchone()

    if not result:
        return None

    user_id, expires_at = result

    # Check if session has expired
    if expires_at:
        exp = expires_at if expires_at.tzinfo else expires_at.replace(tzinfo=timezone.utc)
        if exp < datetime.now(timezone.utc):
            return None

    return user_id


async def get_current_user(request: Request, db: Session = Depends(get_db)) -> str:
    """
    FastAPI dependency for REST endpoints.
    Reads the session token from the Authorization header (Bearer token)
    and validates it against the Better Auth session table.
    Returns the authenticated user_id.
    """
    auth_header = request.headers.get("Authorization")
    if not auth_header or not auth_header.startswith("Bearer "):
        raise HTTPException(
            status_code=401,
            detail="Missing or invalid Authorization header"
        )

    token = auth_header.split(" ", 1)[1]
    user_id = _validate_session_token(db, token)
    if not user_id:
        raise HTTPException(status_code=401, detail="Invalid or expired session")

    return user_id


def validate_ws_token(db: Session, token: str) -> str | None:
    """
    For WebSocket endpoints.
    Validates the session token and returns user_id, or None if invalid.
    """
    if not token:
        return None
    return _validate_session_token(db, token)
