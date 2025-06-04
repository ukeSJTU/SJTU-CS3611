"""
Test module for storage interface and implementations.

This module provides comprehensive tests for the encryption storage system,
including both FileSystemStorage and KeyringStorage implementations.
All tests use mocking to prevent environment pollution.
"""

import base64
import json
import os
from pathlib import Path
from typing import TYPE_CHECKING, Optional
from unittest.mock import Mock, patch

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ed25519

from src.utils.encrypt.storage import (
    FileSystemStorage,
    KeyManager,
    KeyringStorage,
    KeyType,
    StorageInterface,
    StoredKey,
)

if TYPE_CHECKING:
    from pytest_mock.plugin import MockerFixture


@pytest.mark.unit
class TestStoredKey:
    """Test cases for the StoredKey dataclass."""

    def test_stored_key_creation(self) -> None:
        """Test creating a StoredKey instance."""
        key_data = b"test_key_data"
        metadata = {"algorithm": "ed25519", "created": "2024-01-01"}

        stored_key = StoredKey(
            key_type=KeyType.IDENTITY,
            key_id="test_user",
            data=key_data,
            metadata=metadata,
        )

        assert stored_key.key_type == KeyType.IDENTITY
        assert stored_key.key_id == "test_user"
        assert stored_key.data == key_data
        assert stored_key.metadata == metadata

    def test_stored_key_default_metadata(self) -> None:
        """Test StoredKey with default empty metadata."""
        stored_key = StoredKey(
            key_type=KeyType.SIGNAL_SESSION, key_id="session_123", data=b"session_data"
        )

        assert stored_key.metadata == {}


@pytest.mark.unit
class TestFileSystemStorage:
    """Test cases for FileSystemStorage implementation."""

    def test_filesystem_storage_init(self, tmp_path: Path) -> None:
        """Test FileSystemStorage initialization."""
        storage = FileSystemStorage(str(tmp_path))

        assert storage.storage_dir == str(tmp_path)

        # Check that directories for each key type are created
        for key_type in KeyType:
            key_dir = tmp_path / key_type.value
            assert key_dir.exists()
            assert key_dir.is_dir()

    def test_save_and_load_key(self, tmp_path: Path) -> None:
        """Test saving and loading a key."""
        storage = FileSystemStorage(str(tmp_path))

        stored_key = StoredKey(
            key_type=KeyType.IDENTITY,
            key_id="test_user",
            data=b"test_key_data",
            metadata={"algorithm": "ed25519"},
        )

        # Save the key
        assert storage.save_key(stored_key) is True

        # Load the key
        loaded_key = storage.load_key(KeyType.IDENTITY, "test_user")
        assert loaded_key is not None
        assert loaded_key.key_type == KeyType.IDENTITY
        assert loaded_key.key_id == "test_user"
        assert loaded_key.data == b"test_key_data"
        assert loaded_key.metadata == {"algorithm": "ed25519"}

    def test_load_nonexistent_key(self, tmp_path: Path) -> None:
        """Test loading a nonexistent key returns None."""
        storage = FileSystemStorage(str(tmp_path))

        loaded_key = storage.load_key(KeyType.IDENTITY, "nonexistent")
        assert loaded_key is None

    def test_delete_key(self, tmp_path: Path) -> None:
        """Test deleting a key."""
        storage = FileSystemStorage(str(tmp_path))

        stored_key = StoredKey(
            key_type=KeyType.IDENTITY, key_id="test_user", data=b"test_key_data"
        )

        # Save and then delete the key
        storage.save_key(stored_key)
        assert storage.delete_key(KeyType.IDENTITY, "test_user") is True

        # Verify key is deleted
        loaded_key = storage.load_key(KeyType.IDENTITY, "test_user")
        assert loaded_key is None

    def test_delete_nonexistent_key(self, tmp_path: Path) -> None:
        """Test deleting a nonexistent key returns False."""
        storage = FileSystemStorage(str(tmp_path))

        assert storage.delete_key(KeyType.IDENTITY, "nonexistent") is False

    def test_list_keys(self, tmp_path: Path) -> None:
        """Test listing keys."""
        storage = FileSystemStorage(str(tmp_path))

        # Save multiple keys
        keys = [
            StoredKey(KeyType.IDENTITY, "user1", b"data1"),
            StoredKey(KeyType.IDENTITY, "user2", b"data2"),
            StoredKey(KeyType.SIGNAL_SESSION, "session1", b"session_data"),
        ]

        for key in keys:
            storage.save_key(key)

        # List all keys
        all_keys = storage.list_keys()
        assert "identity/user1" in all_keys
        assert "identity/user2" in all_keys
        assert "signal_session/session1" in all_keys

        # List identity keys only (sort for consistent test results)
        identity_keys = sorted(storage.list_keys(KeyType.IDENTITY))
        assert identity_keys == ["user1", "user2"]

        # List session keys only
        session_keys = storage.list_keys(KeyType.SIGNAL_SESSION)
        assert session_keys == ["session1"]

    def test_clear_all_keys(self, tmp_path: Path) -> None:
        """Test clearing all keys."""
        storage = FileSystemStorage(str(tmp_path))

        # Save some keys
        stored_key = StoredKey(KeyType.IDENTITY, "test_user", b"test_data")
        storage.save_key(stored_key)

        # Clear all keys
        assert storage.clear_all_keys() is True

        # Verify keys are cleared
        assert storage.list_keys() == []

        # Verify directories still exist
        for key_type in KeyType:
            key_dir = tmp_path / key_type.value
            assert key_dir.exists()

    def test_backup_and_restore_keys(self, tmp_path: Path) -> None:
        """Test backing up and restoring keys."""
        storage = FileSystemStorage(str(tmp_path))
        backup_path = str(
            tmp_path.parent / "backup_storage"
        )  # Use separate backup path outside tmp_path

        # Save some keys
        keys = [
            StoredKey(KeyType.IDENTITY, "user1", b"data1"),
            StoredKey(KeyType.SIGNAL_SESSION, "session1", b"session_data"),
        ]

        for key in keys:
            storage.save_key(key)

        # Backup keys
        assert storage.backup_keys(backup_path) is True
        assert Path(backup_path).exists()

        # Clear original keys
        storage.clear_all_keys()
        assert storage.list_keys() == []

        # Restore from backup
        assert storage.restore_keys(backup_path) is True

        # Verify keys are restored
        loaded_key1 = storage.load_key(KeyType.IDENTITY, "user1")
        assert loaded_key1 is not None
        assert loaded_key1.data == b"data1"

        loaded_key2 = storage.load_key(KeyType.SIGNAL_SESSION, "session1")
        assert loaded_key2 is not None
        assert loaded_key2.data == b"session_data"

    def test_safe_key_id_handling(self, tmp_path: Path) -> None:
        """Test that unsafe characters in key IDs are handled safely."""
        storage = FileSystemStorage(str(tmp_path))

        stored_key = StoredKey(
            key_type=KeyType.IDENTITY,
            key_id="user/with\\unsafe:chars",
            data=b"test_data",
        )

        # Should save successfully without issues
        assert storage.save_key(stored_key) is True

        # Should be able to load it back
        loaded_key = storage.load_key(KeyType.IDENTITY, "user/with\\unsafe:chars")
        assert loaded_key is not None
        assert loaded_key.data == b"test_data"


@pytest.mark.unit
class TestKeyringStorage:
    """Test cases for KeyringStorage implementation."""

    @patch("src.utils.encrypt.storage.keyring")
    def test_keyring_storage_init(self, mock_keyring: Mock) -> None:
        """Test KeyringStorage initialization."""
        mock_keyring.get_keyring.return_value = Mock()

        storage = KeyringStorage("TestService", "test_user")

        assert storage.service_name == "TestService"
        assert storage.username == "test_user"
        mock_keyring.get_keyring.assert_called_once()

    @patch("src.utils.encrypt.storage.keyring")
    def test_keyring_storage_init_failure(self, mock_keyring: Mock) -> None:
        """Test KeyringStorage initialization failure."""
        mock_keyring.get_keyring.side_effect = Exception("Keyring not available")

        with pytest.raises(RuntimeError, match="Keyring service not available"):
            KeyringStorage()

    @patch("src.utils.encrypt.storage.keyring")
    def test_save_and_load_key(self, mock_keyring: Mock) -> None:
        """Test saving and loading a key with keyring."""
        mock_keyring.get_keyring.return_value = Mock()
        mock_keyring.set_password = Mock()
        mock_keyring.get_password = Mock()

        storage = KeyringStorage("TestService", "test_user")

        stored_key = StoredKey(
            key_type=KeyType.IDENTITY,
            key_id="test_user",
            data=b"test_key_data",
            metadata={"algorithm": "ed25519"},
        )

        # Mock successful save
        mock_keyring.set_password.return_value = None
        assert storage.save_key(stored_key) is True

        # Mock successful load
        storage_data = {
            "key_type": "identity",
            "key_id": "test_user",
            "data": base64.b64encode(b"test_key_data").decode("utf-8"),
            "metadata": {"algorithm": "ed25519"},
        }
        mock_keyring.get_password.return_value = json.dumps(storage_data)

        loaded_key = storage.load_key(KeyType.IDENTITY, "test_user")
        assert loaded_key is not None
        assert loaded_key.key_type == KeyType.IDENTITY
        assert loaded_key.key_id == "test_user"
        assert loaded_key.data == b"test_key_data"
        assert loaded_key.metadata == {"algorithm": "ed25519"}

    @patch("src.utils.encrypt.storage.keyring")
    def test_load_nonexistent_key_keyring(self, mock_keyring: Mock) -> None:
        """Test loading a nonexistent key from keyring returns None."""
        mock_keyring.get_keyring.return_value = Mock()
        mock_keyring.get_password.return_value = None

        storage = KeyringStorage("TestService", "test_user")

        loaded_key = storage.load_key(KeyType.IDENTITY, "nonexistent")
        assert loaded_key is None

    @patch("src.utils.encrypt.storage.keyring")
    def test_delete_key_keyring(self, mock_keyring: Mock) -> None:
        """Test deleting a key from keyring."""
        mock_keyring.get_keyring.return_value = Mock()
        mock_keyring.get_password.return_value = "some_data"
        mock_keyring.delete_password = Mock()

        storage = KeyringStorage("TestService", "test_user")

        assert storage.delete_key(KeyType.IDENTITY, "test_user") is True
        mock_keyring.delete_password.assert_called_once()

    @patch("src.utils.encrypt.storage.keyring")
    def test_list_keys_keyring(self, mock_keyring: Mock) -> None:
        """Test listing keys from keyring."""
        mock_keyring.get_keyring.return_value = Mock()

        def mock_get_password(service: str, key: str) -> Optional[str]:
            if "index.identity" in key:
                return json.dumps({"keys": ["user1", "user2"]})
            elif "index.signal_session" in key:
                return json.dumps({"keys": ["session1"]})
            return None

        mock_keyring.get_password.side_effect = mock_get_password

        storage = KeyringStorage("TestService", "test_user")

        # Test listing specific key type
        identity_keys = storage.list_keys(KeyType.IDENTITY)
        assert identity_keys == ["user1", "user2"]

        session_keys = storage.list_keys(KeyType.SIGNAL_SESSION)
        assert session_keys == ["session1"]

    @patch("src.utils.encrypt.storage.keyring")
    def test_clear_all_keys_keyring(self, mock_keyring: Mock) -> None:
        """Test clearing all keys from keyring."""
        mock_keyring.get_keyring.return_value = Mock()
        mock_keyring.get_password.return_value = json.dumps({"keys": ["user1"]})
        mock_keyring.delete_password = Mock()

        storage = KeyringStorage("TestService", "test_user")

        assert storage.clear_all_keys() is True

    @patch("src.utils.encrypt.storage.keyring")
    def test_backup_keys_keyring(self, mock_keyring: Mock, tmp_path: Path) -> None:
        """Test backing up keys from keyring."""
        mock_keyring.get_keyring.return_value = Mock()

        def mock_get_password(service: str, key: str) -> Optional[str]:
            if "index.identity" in key:
                return json.dumps({"keys": ["user1"]})
            elif "TestService.identity.user1" in key:
                return json.dumps(
                    {
                        "key_type": "identity",
                        "key_id": "user1",
                        "data": base64.b64encode(b"test_data").decode("utf-8"),
                        "metadata": {},
                    }
                )
            return None

        mock_keyring.get_password.side_effect = mock_get_password

        storage = KeyringStorage("TestService", "test_user")
        backup_path = tmp_path / "backup.json"

        assert storage.backup_keys(str(backup_path)) is True
        assert backup_path.exists()

        # Verify backup content
        with open(backup_path) as f:
            backup_data = json.load(f)

        assert "identity" in backup_data
        assert "user1" in backup_data["identity"]

    @patch("src.utils.encrypt.storage.keyring")
    @patch.dict(os.environ, {"WHISPER_USER": "env_user"}, clear=True)
    def test_username_usage_documentation(self, mock_keyring: Mock) -> None:
        """Test that username parameter usage is properly documented."""
        # This test verifies that the username parameter is documented
        # and that we understand it's used as the keyring account identifier
        mock_keyring.get_keyring.return_value = Mock()

        storage = KeyringStorage("TestService", "specific_user")

        # The username should be stored and used as the keyring account identifier
        assert storage.username == "specific_user"

        # When username is not provided, it should default to USER env var or "default_user"
        storage2 = KeyringStorage("TestService")
        assert storage2.username == "env_user"


@pytest.mark.unit
class TestKeyManager:
    """Test cases for KeyManager high-level interface."""

    def test_key_manager_init(self, tmp_path: Path) -> None:
        """Test KeyManager initialization."""
        storage = FileSystemStorage(str(tmp_path))
        manager = KeyManager(storage)

        assert manager.storage == storage

    def test_key_manager_default_storage(self, mocker: "MockerFixture") -> None:
        """Test KeyManager with default storage."""
        # Mock the default storage directory to avoid creating files in real location
        mock_storage = mocker.patch("src.utils.encrypt.storage.FileSystemStorage")

        manager = KeyManager()

        assert manager.storage is not None
        mock_storage.assert_called_once()

    def test_save_and_load_identity_key_ed25519(self, tmp_path: Path) -> None:
        """Test saving and loading Ed25519 identity keys."""
        storage = FileSystemStorage(str(tmp_path))
        manager = KeyManager(storage)

        # Generate an Ed25519 key pair
        private_key = ed25519.Ed25519PrivateKey.generate()

        # Save the key
        assert manager.save_identity_key("test_user", private_key) is True

        # Load the key
        loaded_key = manager.load_identity_key("test_user")
        assert loaded_key is not None
        assert isinstance(loaded_key, ed25519.Ed25519PrivateKey)

        # Verify the keys are the same by comparing their public keys
        original_public = private_key.public_key()
        loaded_public = loaded_key.public_key()

        original_public_bytes = original_public.public_bytes(
            encoding=serialization.Encoding.Raw, format=serialization.PublicFormat.Raw
        )
        loaded_public_bytes = loaded_public.public_bytes(
            encoding=serialization.Encoding.Raw, format=serialization.PublicFormat.Raw
        )

        assert original_public_bytes == loaded_public_bytes

    def test_save_identity_key_bytes(self, tmp_path: Path) -> None:
        """Test saving identity key as raw bytes."""
        storage = FileSystemStorage(str(tmp_path))
        manager = KeyManager(storage)

        # Use a valid 32-byte key for Ed25519
        key_bytes = os.urandom(32)

        # Save the key bytes
        assert manager.save_identity_key("test_user", key_bytes) is True

        # Load the key - should return an Ed25519PrivateKey since it's valid length
        loaded_key = manager.load_identity_key("test_user")
        assert loaded_key is not None
        assert isinstance(loaded_key, ed25519.Ed25519PrivateKey)

    def test_save_identity_key_invalid_type(self, tmp_path: Path) -> None:
        """Test saving identity key with invalid type."""
        storage = FileSystemStorage(str(tmp_path))
        manager = KeyManager(storage)

        # Try to save an invalid key type
        assert manager.save_identity_key("test_user", "invalid_key") is False

    def test_load_nonexistent_identity_key(self, tmp_path: Path) -> None:
        """Test loading a nonexistent identity key."""
        storage = FileSystemStorage(str(tmp_path))
        manager = KeyManager(storage)

        loaded_key = manager.load_identity_key("nonexistent")
        assert loaded_key is None

    def test_signal_session_management(self, tmp_path: Path) -> None:
        """Test Signal session management."""
        storage = FileSystemStorage(str(tmp_path))
        manager = KeyManager(storage)

        session_data = b"test_session_data"
        session_id = "user1-user2-session"

        # Save session
        assert manager.save_signal_session(session_id, session_data) is True

        # Load session
        loaded_session = manager.load_signal_session(session_id)
        assert loaded_session == session_data

        # List sessions
        sessions = manager.list_signal_sessions()
        assert session_id in sessions

    def test_utility_methods_delegation(self, tmp_path: Path) -> None:
        """Test that utility methods properly delegate to storage interface."""
        storage = FileSystemStorage(str(tmp_path))
        manager = KeyManager(storage)

        # Save some data first
        stored_key = StoredKey(KeyType.IDENTITY, "test_user", b"test_data")
        storage.save_key(stored_key)

        # Test clear_all_keys delegation
        assert manager.clear_all_keys() is True
        assert storage.list_keys() == []

        # Re-save data for backup/restore test
        storage.save_key(stored_key)

        # Test backup_keys delegation - use a backup path outside storage directory
        backup_path = str(tmp_path.parent / "manager_backup_storage")
        assert manager.backup_keys(backup_path) is True

        # Clear and test restore_keys delegation
        manager.clear_all_keys()
        assert manager.restore_keys(backup_path) is True

        loaded_key = storage.load_key(KeyType.IDENTITY, "test_user")
        assert loaded_key is not None


@pytest.mark.unit
class TestKeyTypes:
    """Test cases for KeyType enum."""

    def test_key_type_values(self) -> None:
        """Test KeyType enum values."""
        assert KeyType.IDENTITY.value == "identity"
        assert KeyType.SIGNED_PRE_KEY.value == "signed_pre_key"
        assert KeyType.ONE_TIME_PRE_KEY.value == "one_time_pre_key"
        assert KeyType.SIGNAL_SESSION.value == "signal_session"

    def test_key_type_iteration(self) -> None:
        """Test that we can iterate over all KeyType values."""
        key_types = list(KeyType)
        assert len(key_types) == 4
        assert KeyType.IDENTITY in key_types
        assert KeyType.SIGNED_PRE_KEY in key_types
        assert KeyType.ONE_TIME_PRE_KEY in key_types
        assert KeyType.SIGNAL_SESSION in key_types


@pytest.mark.unit
class TestStorageInterfaceCompliance:
    """Test that implementations comply with the StorageInterface."""

    def test_filesystem_storage_implements_interface(self, tmp_path: Path) -> None:
        """Test that FileSystemStorage properly implements StorageInterface."""
        storage = FileSystemStorage(str(tmp_path))
        assert isinstance(storage, StorageInterface)

        # Test all required methods exist and are callable
        assert callable(getattr(storage, "save_key"))
        assert callable(getattr(storage, "load_key"))
        assert callable(getattr(storage, "delete_key"))
        assert callable(getattr(storage, "list_keys"))
        assert callable(getattr(storage, "clear_all_keys"))
        assert callable(getattr(storage, "backup_keys"))
        assert callable(getattr(storage, "restore_keys"))

    @patch("src.utils.encrypt.storage.keyring")
    def test_keyring_storage_implements_interface(self, mock_keyring: Mock) -> None:
        """Test that KeyringStorage properly implements StorageInterface."""
        mock_keyring.get_keyring.return_value = Mock()
        storage = KeyringStorage()
        assert isinstance(storage, StorageInterface)

        # Test all required methods exist and are callable
        assert callable(getattr(storage, "save_key"))
        assert callable(getattr(storage, "load_key"))
        assert callable(getattr(storage, "delete_key"))
        assert callable(getattr(storage, "list_keys"))
        assert callable(getattr(storage, "clear_all_keys"))
        assert callable(getattr(storage, "backup_keys"))
        assert callable(getattr(storage, "restore_keys"))
