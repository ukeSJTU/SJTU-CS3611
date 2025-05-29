"""
Database operations for user session management.

This module provides functions for creating, retrieving, and managing user sessions
including authentication tokens and ephemeral public keys for E2EE communication.
"""

from datetime import UTC, datetime, timedelta
from typing import Optional

import aiosqlite

from src.common.logger import logger
from src.common.models import SessionToken, UserId, UserSession


async def create_session(
    db: aiosqlite.Connection,
    user_id: str,
    token: Optional[str] = None,
    expires_in_hours: int = 24,
) -> Optional[UserSession]:
    """
    Create a new session for a user.

    This function creates a new authenticated session for a user, generating
    a session token and optionally storing an ephemeral public key for E2EE
    communication during this session.

    Args:
        db: Database connection
        user_id: ID of the user to create a session for
        token: Optional token to use (generated if not provided)
        expires_in_hours: Session expiration time in hours (default: 24)

    Returns:
        UserSession object if successful, None otherwise

    Raises:
        Exception: If database operation fails
    """
    try:
        # Generate token and timestamps
        if token is None:
            token = UserSession.generate_token()

        created_at = datetime.now(UTC)
        expires_at = created_at + timedelta(hours=expires_in_hours)

        # Insert the new session with ephemeral key support
        query = """
            INSERT INTO user_sessions (token, user_id, created_at, expires_at)
            VALUES (?, ?, ?, ?)
        """

        cursor = await db.execute(query, (token, user_id, created_at, expires_at))
        await db.commit()

        # Return the created session
        session = UserSession(
            id=cursor.lastrowid,
            token=SessionToken(token),
            user_id=UserId(user_id),
            created_at=created_at,
            expires_at=expires_at,
        )

        session_info = (
            f"Created new session for user {user_id}, expires at {expires_at}"
        )
        logger.info(session_info)
        return session

    except Exception as e:
        logger.error(f"Error creating session for user {user_id}: {str(e)}")
        await db.rollback()
        return None


async def get_session_by_token(
    db: aiosqlite.Connection, token: str
) -> Optional[UserSession]:
    """
    Retrieve a session by its token.

    This function retrieves an active (non-expired) session by its token,
    including any associated ephemeral public key.

    Args:
        db: Database connection
        token: The session token to lookup

    Returns:
        UserSession object if found and valid, None otherwise

    Raises:
        Exception: If database operation fails
    """
    try:
        query = """
            SELECT id, token, user_id, created_at, expires_at
            FROM user_sessions
            WHERE token = ? AND expires_at > ?
        """

        current_time = datetime.now(UTC)

        async with db.execute(query, (token, current_time)) as cursor:
            row = await cursor.fetchone()
            if row:
                return UserSession(
                    id=row[0],
                    token=SessionToken(row[1]),
                    user_id=UserId(row[2]),
                    created_at=row[3],
                    expires_at=row[4],
                )
            return None

    except Exception as e:
        logger.error(f"Error retrieving session by token: {str(e)}")
        return None


async def update_session_ephemeral_key(db: aiosqlite.Connection, token: str) -> bool:
    """
    Update the ephemeral public key for an existing session.

    This function allows updating the ephemeral public key associated with
    a session, useful for key rotation during long-lived sessions.

    Args:
        db: Database connection
        token: The session token to update

    Returns:
        True if successful, False otherwise

    Raises:
        Exception: If database operation fails
    """
    try:
        # Only update if session exists and is not expired
        current_time = datetime.now(UTC)
        query = """
            UPDATE user_sessions 
            WHERE token = ? AND expires_at > ?
        """

        cursor = await db.execute(query, (token, current_time))
        await db.commit()

        if cursor.rowcount > 0:
            logger.info(f"Updated ephemeral key for session {token[:8]}...")
            return True
        else:
            logger.warning(f"Session {token[:8]}... not found or expired")
            return False

    except Exception as e:
        logger.error(f"Error updating ephemeral key for session: {str(e)}")
        await db.rollback()
        return False


async def get_session_ephemeral_key(
    db: aiosqlite.Connection, token: str
) -> Optional[str]:
    """
    Retrieve just the ephemeral public key for a session.

    This is a lightweight function to get only the ephemeral key without
    retrieving the full session object.

    Args:
        db: Database connection
        token: The session token to lookup

    Returns:
        Base64 encoded ephemeral public key if found, None otherwise

    Raises:
        Exception: If database operation fails
    """
    try:
        current_time = datetime.now(UTC)
        query = """
            FROM user_sessions
            WHERE token = ? AND expires_at > ?
        """

        async with db.execute(query, (token, current_time)) as cursor:
            row = await cursor.fetchone()
            return row[0] if row else None

    except Exception as e:
        logger.error(f"Error retrieving ephemeral key for session: {str(e)}")
        return None


async def validate_session(db: aiosqlite.Connection, token: str) -> Optional[str]:
    """
    Validate a session token and return the associated user_id if valid.

    This function checks if a session token is valid (exists and not expired)
    and returns the user_id associated with it.

    Args:
        db: Database connection
        token: The session token to validate

    Returns:
        user_id if session is valid, None otherwise

    Raises:
        Exception: If database operation fails
    """
    session = await get_session_by_token(db, token)
    if session:
        return str(session.user_id)
    return None


async def delete_session(db: aiosqlite.Connection, token: str) -> bool:
    """
    Delete a session (logout).

    This function removes a session from the database, effectively logging
    out the user from that particular session.

    Args:
        db: Database connection
        token: The session token to delete

    Returns:
        True if successful, False otherwise

    Raises:
        Exception: If database operation fails
    """
    try:
        query = "DELETE FROM user_sessions WHERE token = ?"
        cursor = await db.execute(query, (token,))
        await db.commit()

        if cursor.rowcount > 0:
            logger.info(f"Deleted session with token {token[:8]}...")
            return True
        else:
            logger.warning(f"Session with token {token[:8]}... not found")
            return False

    except Exception as e:
        logger.error(f"Error deleting session: {str(e)}")
        await db.rollback()
        return False


async def delete_all_user_sessions(db: aiosqlite.Connection, user_id: str) -> bool:
    """
    Delete all sessions for a specific user.

    This function removes all active sessions for a user, effectively
    logging them out from all devices/sessions.

    Args:
        db: Database connection
        user_id: ID of the user whose sessions should be deleted

    Returns:
        True if successful, False otherwise

    Raises:
        Exception: If database operation fails
    """
    try:
        query = "DELETE FROM user_sessions WHERE user_id = ?"
        cursor = await db.execute(query, (user_id,))
        await db.commit()

        deleted_count = cursor.rowcount
        logger.info(f"Deleted {deleted_count} sessions for user {user_id}")
        return True

    except Exception as e:
        logger.error(f"Error deleting all sessions for user {user_id}: {str(e)}")
        await db.rollback()
        return False


async def clean_expired_sessions(db: aiosqlite.Connection) -> int:
    """
    Clean up expired sessions and return the number of deleted sessions.

    This function should be called periodically to remove expired sessions
    from the database to prevent storage bloat and maintain security.

    Args:
        db: Database connection

    Returns:
        Number of expired sessions deleted

    Raises:
        Exception: If database operation fails
    """
    try:
        current_time = datetime.now(UTC)
        query = "DELETE FROM user_sessions WHERE expires_at <= ?"
        cursor = await db.execute(query, (current_time,))
        await db.commit()

        deleted_count = cursor.rowcount
        if deleted_count > 0:
            logger.info(f"Cleaned up {deleted_count} expired sessions")
        return deleted_count

    except Exception as e:
        logger.error(f"Error cleaning expired sessions: {str(e)}")
        await db.rollback()
        return 0


async def get_sessions_for_user(
    db: aiosqlite.Connection, user_id: str, include_expired: bool = False
) -> list[UserSession]:
    """
    Get all sessions for a specific user.

    This function retrieves all sessions (active or all) for a given user,
    useful for administrative purposes or multi-device session management.

    Args:
        db: Database connection
        user_id: ID of the user whose sessions to retrieve
        include_expired: Whether to include expired sessions (default: False)

    Returns:
        List of UserSession objects

    Raises:
        Exception: If database operation fails
    """
    try:
        if include_expired:
            query = """
                SELECT id, token, user_id, created_at, expires_at
                FROM user_sessions
                WHERE user_id = ?
                ORDER BY created_at DESC
            """
            params = (user_id,)
        else:
            current_time = datetime.now(UTC)
            query = """
                SELECT id, token, user_id, created_at, expires_at
                FROM user_sessions
                WHERE user_id = ? AND expires_at > ?
                ORDER BY created_at DESC
            """
            params = (user_id, current_time)

        sessions = []
        async with db.execute(query, params) as cursor:
            async for row in cursor:
                sessions.append(
                    UserSession(
                        id=row[0],
                        token=SessionToken(row[1]),
                        user_id=UserId(row[2]),
                        created_at=row[3],
                        expires_at=row[4],
                    )
                )

        return sessions

    except Exception as e:
        logger.error(f"Error retrieving sessions for user {user_id}: {str(e)}")
        return []


async def extend_session_expiry(
    db: aiosqlite.Connection, token: str, extend_hours: int = 24
) -> bool:
    """
    Extend the expiry time of an existing session.

    This function can be used to extend the lifetime of an active session,
    useful for "remember me" functionality or extending sessions for active users.

    Args:
        db: Database connection
        token: The session token to extend
        extend_hours: Number of hours to extend the session by (default: 24)

    Returns:
        True if successful, False otherwise

    Raises:
        Exception: If database operation fails
    """
    try:
        current_time = datetime.now(UTC)
        new_expiry = current_time + timedelta(hours=extend_hours)

        query = """
            UPDATE user_sessions 
            SET expires_at = ? 
            WHERE token = ? AND expires_at > ?
        """

        cursor = await db.execute(query, (new_expiry, token, current_time))
        await db.commit()

        if cursor.rowcount > 0:
            logger.info(f"Extended session {token[:8]}... to expire at {new_expiry}")
            return True
        else:
            logger.warning(f"Session {token[:8]}... not found or already expired")
            return False

    except Exception as e:
        logger.error(f"Error extending session expiry: {str(e)}")
        await db.rollback()
        return False
