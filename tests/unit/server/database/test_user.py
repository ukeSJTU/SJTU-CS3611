"""Tests for user database access layer."""

import aiosqlite
import pytest

from src.server.database.user import (
    create_user,
    get_user_by_username,
    hash_password,
    verify_password,
)


class TestUserDatabaseOperations:
    """Test suite for user database operations."""

    @pytest.mark.db
    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_hash_password(self) -> None:
        """Test password hashing functionality."""
        password = "test_password_123"
        hashed = hash_password(password)

        assert hashed is not None
        assert isinstance(hashed, str)
        assert hashed != password
        assert len(hashed) > 0

    @pytest.mark.db
    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_create_user_success(
        self, db_connection: "aiosqlite.Connection"
    ) -> None:
        """Test successful user creation."""
        username = "testuser"
        password = "secure_password"

        user = await create_user(db_connection, username, password)

        assert user is not None
        assert user.username == username
        assert user.user_id.startswith("usr_")
        assert user.hashed_password != password
        assert user.created_at is not None

    @pytest.mark.db
    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_create_duplicate_user(
        self, db_connection: "aiosqlite.Connection"
    ) -> None:
        """Test that creating a duplicate username fails gracefully."""
        username = "duplicateuser"
        password = "password123"

        # Create first user
        user1 = await create_user(db_connection, username, password)
        assert user1 is not None

        # Attempt to create duplicate user
        user2 = await create_user(db_connection, username, password)
        assert user2 is None

    @pytest.mark.db
    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_get_user_by_username_success(
        self, db_connection: "aiosqlite.Connection"
    ) -> None:
        """Test retrieving an existing user by username."""
        username = "getuser"
        password = "password456"

        # Create user first
        created_user = await create_user(db_connection, username, password)
        assert created_user is not None

        # Retrieve user
        retrieved_user = await get_user_by_username(db_connection, username)

        assert retrieved_user is not None
        assert retrieved_user.username == username
        assert retrieved_user.user_id == created_user.user_id
        assert retrieved_user.hashed_password == created_user.hashed_password

    @pytest.mark.db
    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_get_user_by_username_not_found(
        self, db_connection: "aiosqlite.Connection"
    ) -> None:
        """Test retrieving a non-existent user returns None."""
        result = await get_user_by_username(db_connection, "nonexistent_user")
        assert result is None

    @pytest.mark.db
    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_verify_password_success(
        self, db_connection: "aiosqlite.Connection"
    ) -> None:
        """Test successful password verification."""
        username = "verifyuser"
        password = "correct_password"

        # Create user
        created_user = await create_user(db_connection, username, password)
        assert created_user is not None

        # Verify correct password
        verified_user = await verify_password(db_connection, username, password)

        assert verified_user is not None
        assert verified_user.username == username
        assert verified_user.user_id == created_user.user_id

    @pytest.mark.db
    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_verify_password_failure(
        self, db_connection: "aiosqlite.Connection"
    ) -> None:
        """Test password verification with wrong password."""
        username = "wrongpassuser"
        correct_password = "correct_password"
        wrong_password = "wrong_password"

        # Create user
        created_user = await create_user(db_connection, username, correct_password)
        assert created_user is not None

        # Verify wrong password
        result = await verify_password(db_connection, username, wrong_password)
        assert result is None

    @pytest.mark.db
    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_verify_password_nonexistent_user(
        self, db_connection: "aiosqlite.Connection"
    ) -> None:
        """Test password verification for non-existent user."""
        result = await verify_password(db_connection, "nonexistent", "password")
        assert result is None
