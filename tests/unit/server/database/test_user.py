"""Tests for user database access layer."""

from typing import TYPE_CHECKING

import aiosqlite
import pytest

from src.server.database.user import (
    create_user,
    get_user_by_user_id,
    get_user_by_username,
    hash_password,
    update_user_identity_public_key,
    verify_password,
)

if TYPE_CHECKING:
    pass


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
        assert user.b64_identity_public_key is None
        assert user.created_at is not None

    @pytest.mark.db
    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_create_user_with_identity_key(
        self, db_connection: "aiosqlite.Connection"
    ) -> None:
        """Test successful user creation with identity public key."""
        username = "testuserkey"
        password = "secure_password"
        identity_key = "test_identity_key_b64"

        user = await create_user(db_connection, username, password, identity_key)

        assert user is not None
        assert user.username == username
        assert user.user_id.startswith("usr_")
        assert user.hashed_password != password
        assert user.b64_identity_public_key == identity_key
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
        identity_key = "get_user_identity_key_b64"

        # Create user first
        created_user = await create_user(
            db_connection, username, password, identity_key
        )
        assert created_user is not None

        # Retrieve user
        retrieved_user = await get_user_by_username(db_connection, username)

        assert retrieved_user is not None
        assert retrieved_user.username == username
        assert retrieved_user.user_id == created_user.user_id
        assert retrieved_user.hashed_password == created_user.hashed_password
        assert retrieved_user.b64_identity_public_key == identity_key

    @pytest.mark.db
    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_get_user_by_user_id_success(
        self, db_connection: "aiosqlite.Connection"
    ) -> None:
        """Test retrieving an existing user by user_id."""
        username = "getuserid"
        password = "password789"

        # Create user first
        created_user = await create_user(db_connection, username, password)
        assert created_user is not None

        # Retrieve user by user_id
        retrieved_user = await get_user_by_user_id(
            db_connection, str(created_user.user_id)
        )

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
    async def test_get_user_by_user_id_not_found(
        self, db_connection: "aiosqlite.Connection"
    ) -> None:
        """Test retrieving a non-existent user by user_id returns None."""
        result = await get_user_by_user_id(db_connection, "usr_nonexistent")
        assert result is None

    @pytest.mark.db
    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_update_user_identity_public_key_success(
        self, db_connection: "aiosqlite.Connection"
    ) -> None:
        """Test successful identity public key update."""
        username = "updatekeyuser"
        password = "password000"

        # Create user without identity key
        user = await create_user(db_connection, username, password)
        assert user is not None
        assert user.b64_identity_public_key is None

        # Update identity key
        new_identity_key = "updated_identity_key_b64"
        update_result = await update_user_identity_public_key(
            db_connection, str(user.user_id), new_identity_key
        )
        assert update_result is True

        # Verify the update
        retrieved_user = await get_user_by_user_id(db_connection, str(user.user_id))
        assert retrieved_user is not None
        assert retrieved_user.b64_identity_public_key == new_identity_key

    @pytest.mark.db
    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_update_user_identity_public_key_not_found(
        self, db_connection: "aiosqlite.Connection"
    ) -> None:
        """Test updating identity key for non-existent user."""
        result = await update_user_identity_public_key(
            db_connection, "usr_nonexistent", "some_key_b64"
        )
        assert result is True  # Update operation succeeds but affects 0 rows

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
