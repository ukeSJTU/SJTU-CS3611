"""Tests for prekey database access layer."""

from typing import TYPE_CHECKING

import aiosqlite
import pytest

from src.common.models import OneTimePreKeyId, OTPKeyStatus, SignedPreKeyId, UserId
from src.server.database.prekey import (
    count_active_one_time_pre_keys,
    create_one_time_pre_key,
    create_one_time_pre_keys_batch,
    create_signed_pre_key,
    delete_signed_pre_key,
    delete_used_one_time_pre_keys,
    get_active_one_time_pre_key,
    get_one_time_pre_keys_by_user_id,
    get_signed_pre_key_by_key_id,
    get_signed_pre_key_by_user_id,
)
from src.server.database.user import create_user

if TYPE_CHECKING:
    pass


class TestSignedPreKeyOperations:
    """Test suite for signed pre-key database operations."""

    @pytest.mark.db
    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_create_signed_pre_key_success(
        self, db_connection: "aiosqlite.Connection"
    ) -> None:
        """Test successful signed pre-key creation."""
        # Create a user first
        user = await create_user(db_connection, "spkuser", "password123")
        assert user is not None

        key_id = SignedPreKeyId(12345)
        public_key = "test_public_key_b64"
        signature = "test_signature_b64"

        # Create signed pre-key
        spk = await create_signed_pre_key(
            db_connection, user.user_id, key_id, public_key, signature
        )

        assert spk is not None
        assert spk.user_id == user.user_id
        assert spk.key_id == key_id
        assert spk.b64_public_key == public_key
        assert spk.signature == signature
        assert spk.created_at is not None

    @pytest.mark.db
    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_create_duplicate_signed_pre_key(
        self, db_connection: "aiosqlite.Connection"
    ) -> None:
        """Test that creating duplicate signed pre-key fails gracefully."""
        # Create a user first
        user = await create_user(db_connection, "dupspkuser", "password456")
        assert user is not None

        key_id = SignedPreKeyId(67890)
        public_key = "duplicate_public_key_b64"
        signature = "duplicate_signature_b64"

        # Create first signed pre-key
        spk1 = await create_signed_pre_key(
            db_connection, user.user_id, key_id, public_key, signature
        )
        assert spk1 is not None

        # Attempt to create duplicate
        spk2 = await create_signed_pre_key(
            db_connection, user.user_id, key_id, public_key, signature
        )
        assert spk2 is None

    @pytest.mark.db
    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_get_signed_pre_key_by_user_id_success(
        self, db_connection: "aiosqlite.Connection"
    ) -> None:
        """Test retrieving signed pre-key by user ID."""
        # Create a user first
        user = await create_user(db_connection, "getspkuser", "password789")
        assert user is not None

        key_id = SignedPreKeyId(11111)
        public_key = "get_test_public_key_b64"
        signature = "get_test_signature_b64"

        # Create signed pre-key
        created_spk = await create_signed_pre_key(
            db_connection, user.user_id, key_id, public_key, signature
        )
        assert created_spk is not None

        # Retrieve by user ID
        retrieved_spk = await get_signed_pre_key_by_user_id(db_connection, user.user_id)

        assert retrieved_spk is not None
        assert retrieved_spk.user_id == user.user_id
        assert retrieved_spk.key_id == key_id
        assert retrieved_spk.b64_public_key == public_key
        assert retrieved_spk.signature == signature

    @pytest.mark.db
    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_get_signed_pre_key_by_key_id_success(
        self, db_connection: "aiosqlite.Connection"
    ) -> None:
        """Test retrieving signed pre-key by user ID and key ID."""
        # Create a user first
        user = await create_user(db_connection, "getkeyspkuser", "password000")
        assert user is not None

        key_id = SignedPreKeyId(22222)
        public_key = "getkey_test_public_key_b64"
        signature = "getkey_test_signature_b64"

        # Create signed pre-key
        created_spk = await create_signed_pre_key(
            db_connection, user.user_id, key_id, public_key, signature
        )
        assert created_spk is not None

        # Retrieve by user ID and key ID
        retrieved_spk = await get_signed_pre_key_by_key_id(
            db_connection, user.user_id, key_id
        )

        assert retrieved_spk is not None
        assert retrieved_spk.user_id == user.user_id
        assert retrieved_spk.key_id == key_id
        assert retrieved_spk.b64_public_key == public_key
        assert retrieved_spk.signature == signature

    @pytest.mark.db
    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_get_signed_pre_key_not_found(
        self, db_connection: "aiosqlite.Connection"
    ) -> None:
        """Test retrieving non-existent signed pre-key returns None."""
        fake_user_id = UserId("usr_nonexistent")
        result = await get_signed_pre_key_by_user_id(db_connection, fake_user_id)
        assert result is None

    @pytest.mark.db
    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_delete_signed_pre_key_success(
        self, db_connection: "aiosqlite.Connection"
    ) -> None:
        """Test successful signed pre-key deletion."""
        # Create a user first
        user = await create_user(db_connection, "delspkuser", "password111")
        assert user is not None

        key_id = SignedPreKeyId(33333)
        public_key = "delete_test_public_key_b64"
        signature = "delete_test_signature_b64"

        # Create signed pre-key
        created_spk = await create_signed_pre_key(
            db_connection, user.user_id, key_id, public_key, signature
        )
        assert created_spk is not None

        # Delete the signed pre-key
        delete_result = await delete_signed_pre_key(db_connection, user.user_id, key_id)
        assert delete_result is True

        # Verify it's gone
        retrieved_spk = await get_signed_pre_key_by_key_id(
            db_connection, user.user_id, key_id
        )
        assert retrieved_spk is None

    @pytest.mark.db
    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_delete_signed_pre_key_not_found(
        self, db_connection: "aiosqlite.Connection"
    ) -> None:
        """Test deleting non-existent signed pre-key."""
        fake_user_id = UserId("usr_nonexistent")
        fake_key_id = SignedPreKeyId(99999)
        result = await delete_signed_pre_key(db_connection, fake_user_id, fake_key_id)
        assert result is False


class TestOneTimePreKeyOperations:
    """Test suite for one-time pre-key database operations."""

    @pytest.mark.db
    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_create_one_time_pre_key_success(
        self, db_connection: "aiosqlite.Connection"
    ) -> None:
        """Test successful one-time pre-key creation."""
        # Create a user first
        user = await create_user(db_connection, "otpkuser", "password222")
        assert user is not None

        key_id = OneTimePreKeyId(55555)
        public_key = "otp_test_public_key_b64"

        # Create one-time pre-key
        otpk = await create_one_time_pre_key(
            db_connection, user.user_id, key_id, public_key
        )

        assert otpk is not None
        assert otpk.user_id == user.user_id
        assert otpk.key_id == key_id
        assert otpk.b64_public_key == public_key
        assert otpk.status == OTPKeyStatus.ACTIVE
        assert otpk.created_at is not None

    @pytest.mark.db
    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_create_one_time_pre_keys_batch(
        self, db_connection: "aiosqlite.Connection"
    ) -> None:
        """Test batch creation of one-time pre-keys."""
        # Create a user first
        user = await create_user(db_connection, "batchotpkuser", "password333")
        assert user is not None

        # Prepare batch data
        keys = [
            (OneTimePreKeyId(77777), "batch_key_1_b64"),
            (OneTimePreKeyId(77778), "batch_key_2_b64"),
            (OneTimePreKeyId(77779), "batch_key_3_b64"),
        ]

        # Create batch
        created_keys = await create_one_time_pre_keys_batch(
            db_connection, user.user_id, keys
        )

        assert len(created_keys) == 3
        for i, otpk in enumerate(created_keys):
            assert otpk.user_id == user.user_id
            assert otpk.key_id == keys[i][0]
            assert otpk.b64_public_key == keys[i][1]
            assert otpk.status == OTPKeyStatus.ACTIVE

    @pytest.mark.db
    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_get_active_one_time_pre_key(
        self, db_connection: "aiosqlite.Connection"
    ) -> None:
        """Test retrieving and marking active one-time pre-key as used."""
        # Create a user first
        user = await create_user(db_connection, "activeotpkuser", "password444")
        assert user is not None

        key_id = OneTimePreKeyId(88888)
        public_key = "active_test_public_key_b64"

        # Create one-time pre-key
        created_otpk = await create_one_time_pre_key(
            db_connection, user.user_id, key_id, public_key
        )
        assert created_otpk is not None

        # Retrieve active key (should mark as used)
        retrieved_otpk = await get_active_one_time_pre_key(db_connection, user.user_id)

        assert retrieved_otpk is not None
        assert retrieved_otpk.user_id == user.user_id
        assert retrieved_otpk.key_id == key_id
        assert retrieved_otpk.b64_public_key == public_key
        assert retrieved_otpk.status == OTPKeyStatus.USED

    @pytest.mark.db
    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_get_one_time_pre_keys_by_user_id(
        self, db_connection: "aiosqlite.Connection"
    ) -> None:
        """Test retrieving all one-time pre-keys for a user."""
        # Create a user first
        user = await create_user(db_connection, "getallotpkuser", "password555")
        assert user is not None

        # Create multiple keys
        keys = [
            (OneTimePreKeyId(99991), "getall_key_1_b64"),
            (OneTimePreKeyId(99992), "getall_key_2_b64"),
            (OneTimePreKeyId(99993), "getall_key_3_b64"),
        ]

        created_keys = await create_one_time_pre_keys_batch(
            db_connection, user.user_id, keys
        )
        assert len(created_keys) == 3

        # Retrieve all keys
        all_keys = await get_one_time_pre_keys_by_user_id(db_connection, user.user_id)

        assert len(all_keys) == 3
        for otpk in all_keys:
            assert otpk.user_id == user.user_id
            assert otpk.status == OTPKeyStatus.ACTIVE

    @pytest.mark.db
    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_get_one_time_pre_keys_by_status(
        self, db_connection: "aiosqlite.Connection"
    ) -> None:
        """Test retrieving one-time pre-keys filtered by status."""
        # Create a user first
        user = await create_user(db_connection, "statusotpkuser", "password666")
        assert user is not None

        # Create a key and mark it as used
        key_id = OneTimePreKeyId(99995)
        public_key = "status_test_public_key_b64"

        created_otpk = await create_one_time_pre_key(
            db_connection, user.user_id, key_id, public_key
        )
        assert created_otpk is not None

        # Mark it as used by retrieving it
        used_otpk = await get_active_one_time_pre_key(db_connection, user.user_id)
        assert used_otpk is not None

        # Retrieve only used keys
        used_keys = await get_one_time_pre_keys_by_user_id(
            db_connection, user.user_id, OTPKeyStatus.USED
        )

        assert len(used_keys) == 1
        assert used_keys[0].status == OTPKeyStatus.USED

        # Retrieve only active keys (should be empty)
        active_keys = await get_one_time_pre_keys_by_user_id(
            db_connection, user.user_id, OTPKeyStatus.ACTIVE
        )

        assert len(active_keys) == 0

    @pytest.mark.db
    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_count_active_one_time_pre_keys(
        self, db_connection: "aiosqlite.Connection"
    ) -> None:
        """Test counting active one-time pre-keys."""
        # Create a user first
        user = await create_user(db_connection, "countotpkuser", "password777")
        assert user is not None

        # Initially should be 0
        count = await count_active_one_time_pre_keys(db_connection, user.user_id)
        assert count == 0

        # Create some keys
        keys = [
            (OneTimePreKeyId(99996), "count_key_1_b64"),
            (OneTimePreKeyId(99997), "count_key_2_b64"),
        ]

        created_keys = await create_one_time_pre_keys_batch(
            db_connection, user.user_id, keys
        )
        assert len(created_keys) == 2

        # Count should be 2
        count = await count_active_one_time_pre_keys(db_connection, user.user_id)
        assert count == 2

        # Use one key
        used_otpk = await get_active_one_time_pre_key(db_connection, user.user_id)
        assert used_otpk is not None

        # Count should be 1
        count = await count_active_one_time_pre_keys(db_connection, user.user_id)
        assert count == 1

    @pytest.mark.db
    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_delete_used_one_time_pre_keys(
        self, db_connection: "aiosqlite.Connection"
    ) -> None:
        """Test deleting used one-time pre-keys."""
        # Create a user first
        user = await create_user(db_connection, "deleteusedotpkuser", "password888")
        assert user is not None

        # Create some keys
        keys = [
            (OneTimePreKeyId(99998), "delete_key_1_b64"),
            (OneTimePreKeyId(99999), "delete_key_2_b64"),
        ]

        created_keys = await create_one_time_pre_keys_batch(
            db_connection, user.user_id, keys
        )
        assert len(created_keys) == 2

        # Use one key
        used_otpk = await get_active_one_time_pre_key(db_connection, user.user_id)
        assert used_otpk is not None

        # Delete used keys
        deleted_count = await delete_used_one_time_pre_keys(db_connection, user.user_id)
        assert deleted_count == 1

        # Verify one active key remains
        count = await count_active_one_time_pre_keys(db_connection, user.user_id)
        assert count == 1

        # Verify no used keys remain
        used_keys = await get_one_time_pre_keys_by_user_id(
            db_connection, user.user_id, OTPKeyStatus.USED
        )
        assert len(used_keys) == 0
