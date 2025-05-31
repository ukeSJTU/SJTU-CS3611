"""Tests for session database access layer."""

from typing import TYPE_CHECKING

import aiosqlite
import pytest

from src.server.database.session import (
    clean_expired_sessions,
    create_session,
    delete_session,
    get_session_by_token,
    validate_session,
)
from src.server.database.user import create_user

if TYPE_CHECKING:
    pass


class TestSessionDatabaseOperations:
    """Test suite for session database operations."""

    @pytest.mark.db
    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_create_session_success(
        self, db_connection: "aiosqlite.Connection"
    ) -> None:
        """Test successful session creation."""
        # Create a user first since sessions require valid user_id
        user = await create_user(db_connection, "sessionuser", "password123")
        assert user is not None

        # Create session
        session = await create_session(db_connection, user.user_id)

        assert session is not None
        assert session.user_id == user.user_id
        assert session.token is not None
        assert len(session.token) > 0
        assert session.created_at is not None
        assert session.expires_at is not None
        assert session.expires_at > session.created_at

    @pytest.mark.db
    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_create_session_with_custom_token(
        self, db_connection: "aiosqlite.Connection"
    ) -> None:
        """Test session creation with custom token."""
        # Create a user first
        user = await create_user(db_connection, "tokenuser", "password456")
        assert user is not None

        custom_token = "custom_test_token_123"
        session = await create_session(db_connection, user.user_id, token=custom_token)

        assert session is not None
        assert session.token == custom_token
        assert session.user_id == user.user_id

    @pytest.mark.db
    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_get_session_by_token_success(
        self, db_connection: "aiosqlite.Connection"
    ) -> None:
        """Test retrieving an existing session by token."""
        # Create user and session
        user = await create_user(db_connection, "getuser", "password789")
        assert user is not None

        created_session = await create_session(db_connection, user.user_id)
        assert created_session is not None

        # Retrieve session by token
        retrieved_session = await get_session_by_token(
            db_connection, created_session.token
        )

        assert retrieved_session is not None
        assert retrieved_session.token == created_session.token
        assert retrieved_session.user_id == created_session.user_id
        assert retrieved_session.created_at == created_session.created_at
        assert retrieved_session.expires_at == created_session.expires_at

    @pytest.mark.db
    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_get_session_by_token_not_found(
        self, db_connection: "aiosqlite.Connection"
    ) -> None:
        """Test retrieving a non-existent session returns None."""
        result = await get_session_by_token(db_connection, "nonexistent_token")
        assert result is None

    @pytest.mark.db
    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_validate_session_success(
        self, db_connection: "aiosqlite.Connection"
    ) -> None:
        """Test successful session validation."""
        # Create user and session
        user = await create_user(db_connection, "validateuser", "password000")
        assert user is not None

        session = await create_session(db_connection, user.user_id)
        assert session is not None

        # Validate session
        validated_user_id = await validate_session(db_connection, session.token)

        assert validated_user_id is not None
        assert validated_user_id == user.user_id

    @pytest.mark.db
    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_validate_session_invalid_token(
        self, db_connection: "aiosqlite.Connection"
    ) -> None:
        """Test validation with invalid token."""
        result = await validate_session(db_connection, "invalid_token")
        assert result is None

    @pytest.mark.db
    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_delete_session_success(
        self, db_connection: "aiosqlite.Connection"
    ) -> None:
        """Test successful session deletion."""
        # Create user and session
        user = await create_user(db_connection, "deleteuser", "password111")
        assert user is not None

        session = await create_session(db_connection, user.user_id)
        assert session is not None

        # Delete session
        delete_result = await delete_session(db_connection, session.token)
        assert delete_result is True

        # Verify session is gone
        retrieved_session = await get_session_by_token(db_connection, session.token)
        assert retrieved_session is None

    @pytest.mark.db
    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_delete_session_not_found(
        self, db_connection: "aiosqlite.Connection"
    ) -> None:
        """Test deleting a non-existent session."""
        result = await delete_session(db_connection, "nonexistent_token")
        assert result is False

    @pytest.mark.db
    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_clean_expired_sessions(
        self, db_connection: "aiosqlite.Connection"
    ) -> None:
        """Test cleaning up expired sessions."""
        # Create user and session with very short expiry
        user = await create_user(db_connection, "expireduser", "password222")
        assert user is not None

        # Create session that expires immediately (0 hours)
        session = await create_session(db_connection, user.user_id, expires_in_hours=0)
        assert session is not None

        # Clean expired sessions
        deleted_count = await clean_expired_sessions(db_connection)

        # Should have deleted at least our expired session
        assert deleted_count >= 1

        # Verify session is gone
        retrieved_session = await get_session_by_token(db_connection, session.token)
        assert retrieved_session is None

    @pytest.mark.db
    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_session_expiry_validation(
        self, db_connection: "aiosqlite.Connection"
    ) -> None:
        """Test that expired sessions are not returned by get_session_by_token."""
        # Create user and session with very short expiry
        user = await create_user(db_connection, "expiryuser", "password333")
        assert user is not None

        # Create session that expires immediately
        session = await create_session(db_connection, user.user_id, expires_in_hours=0)
        assert session is not None

        # Try to retrieve expired session
        retrieved_session = await get_session_by_token(db_connection, session.token)
        assert retrieved_session is None
