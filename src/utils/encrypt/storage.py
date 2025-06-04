"""
This module provides a storage interface for the encryption system to securely
manage cryptographic keys and session information.
"""

import base64
import json
import os
import shutil
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any, Dict, List, Optional

import keyring
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ed25519

from src.common.env import DEFAULT_USERNAME, PRIVATE_KEY_DIR
from src.common.logger import logger


class KeyType(Enum):
    """Enum representing different types of keys that can be stored."""

    IDENTITY = "identity"
    SIGNED_PRE_KEY = "signed_pre_key"
    ONE_TIME_PRE_KEY = "one_time_pre_key"
    SIGNAL_SESSION = "signal_session"


@dataclass
class StoredKey:
    """Data structure for stored key information."""

    key_type: KeyType
    key_id: str
    data: bytes
    metadata: Dict[str, Any] = field(default_factory=dict)


class StorageInterface(ABC):
    """
    Abstract base class providing a storage interface for the encryption system.

    This interface defines the core functionality required to save, load,
    and manage cryptographic keys.
    """

    @abstractmethod
    def save_key(self, key: StoredKey) -> bool:
        """
        Save a key to storage.

        Args:
            key: StoredKey object containing the key and its metadata

        Returns:
            bool: True if successful, False otherwise
        """
        pass

    @abstractmethod
    def load_key(self, key_type: KeyType, key_id: str) -> Optional[StoredKey]:
        """
        Load a key from storage.

        Args:
            key_type: Type of key to load
            key_id: Identifier for the key

        Returns:
            Optional[StoredKey]: The stored key if found, None otherwise
        """
        pass

    @abstractmethod
    def delete_key(self, key_type: KeyType, key_id: str) -> bool:
        """
        Delete a key from storage.

        Args:
            key_type: Type of key to delete
            key_id: Identifier for the key

        Returns:
            bool: True if successfully deleted, False otherwise
        """
        pass

    @abstractmethod
    def list_keys(self, key_type: Optional[KeyType] = None) -> List[str]:
        """
        List available keys of a specific type or all keys.

        Args:
            key_type: Optional type of keys to list, if None lists all keys

        Returns:
            List[str]: List of key IDs
        """
        pass

    @abstractmethod
    def clear_all_keys(self) -> bool:
        """
        Clear all stored keys (dangerous operation).

        Returns:
            bool: True if successful, False otherwise
        """
        pass

    @abstractmethod
    def backup_keys(self, backup_path: str) -> bool:
        """
        Create a backup of all keys.

        Args:
            backup_path: Path to save the backup

        Returns:
            bool: True if successful, False otherwise
        """
        pass

    @abstractmethod
    def restore_keys(self, backup_path: str) -> bool:
        """
        Restore keys from a backup.

        Args:
            backup_path: Path to the backup

        Returns:
            bool: True if successful, False otherwise
        """
        pass


class KeyringStorage(StorageInterface):
    """
    Keyring implementation of the StorageInterface.

    This implementation uses the system's keyring service (e.g., Keychain on macOS,
    Credential Manager on Windows, Secret Service on Linux) to securely store
    cryptographic keys. This provides better security than file-based storage
    as keys are encrypted by the OS and require user authentication to access.
    """

    def __init__(self, service_name: str = "Whisper", username: Optional[str] = None):
        """
        Initialize the keyring storage.

        Args:
            service_name: Name of the service to use in the keyring (defaults to "Whisper")
            username: Username to associate with stored keys (defaults to current user).
                     Note: This username is used as the keyring account identifier and may
                     differ from the application username.
        """
        self.service_name = service_name
        # The username parameter in keyring serves as the account identifier
        # for the stored credential. It's used by the keyring to distinguish
        # between different accounts/users for the same service.
        self.username = username or os.environ.get("WHISPER_USER") or DEFAULT_USERNAME

        # Test keyring availability
        try:
            keyring.get_keyring()
        except Exception as e:
            raise RuntimeError(f"Keyring service not available: {e}")

    def _get_keyring_key(self, key_type: KeyType, key_id: str) -> str:
        """
        Generate a unique keyring identifier for a key.

        Args:
            key_type: Type of the key
            key_id: Identifier for the key

        Returns:
            str: Unique keyring identifier
        """
        # Create a hierarchical key structure: service.keytype.keyid
        return f"{self.service_name}.{key_type.value}.{key_id}"

    def _get_metadata_key(self, key_type: KeyType, key_id: str) -> str:
        """
        Generate a unique keyring identifier for key metadata.

        Args:
            key_type: Type of the key
            key_id: Identifier for the key

        Returns:
            str: Unique keyring identifier for metadata
        """
        return f"{self.service_name}.{key_type.value}.{key_id}.metadata"

    def _get_index_key(self, key_type: Optional[KeyType] = None) -> str:
        """
        Generate a keyring identifier for the key index.

        Args:
            key_type: Optional specific key type, if None returns global index key

        Returns:
            str: Keyring identifier for the index
        """
        if key_type:
            return f"{self.service_name}.index.{key_type.value}"
        return f"{self.service_name}.index.global"

    def save_key(self, key: StoredKey) -> bool:
        """
        Save a key to the keyring.

        Args:
            key: StoredKey object containing the key and its metadata

        Returns:
            bool: True if successful, False otherwise
        """
        try:
            # Encode key data as base64 for storage
            key_data_b64 = base64.b64encode(key.data).decode("utf-8")

            # Create the full data structure
            storage_data = {
                "key_type": key.key_type.value,
                "key_id": key.key_id,
                "data": key_data_b64,
                "metadata": key.metadata,
            }

            # Store the key data
            keyring_key = self._get_keyring_key(key.key_type, key.key_id)
            keyring.set_password(
                self.service_name, keyring_key, json.dumps(storage_data)
            )

            # Update the index
            self._update_index(key.key_type, key.key_id, add=True)

            return True
        except Exception as e:
            logger.error(f"Error saving key to keyring: {e}")
            return False

    def load_key(self, key_type: KeyType, key_id: str) -> Optional[StoredKey]:
        """
        Load a key from the keyring.

        Args:
            key_type: Type of key to load
            key_id: Identifier for the key

        Returns:
            Optional[StoredKey]: The stored key if found, None otherwise
        """
        try:
            keyring_key = self._get_keyring_key(key_type, key_id)
            stored_data_json = keyring.get_password(self.service_name, keyring_key)

            if not stored_data_json:
                return None

            stored_data = json.loads(stored_data_json)

            # Reconstruct the StoredKey object
            return StoredKey(
                key_type=KeyType(stored_data["key_type"]),
                key_id=stored_data["key_id"],
                data=base64.b64decode(stored_data["data"]),
                metadata=stored_data.get("metadata", {}),
            )
        except Exception as e:
            logger.error(f"Error loading key from keyring: {e}")
            return None

    def delete_key(self, key_type: KeyType, key_id: str) -> bool:
        """
        Delete a key from the keyring.

        Args:
            key_type: Type of key to delete
            key_id: Identifier for the key

        Returns:
            bool: True if successfully deleted, False otherwise
        """
        try:
            keyring_key = self._get_keyring_key(key_type, key_id)

            # Check if key exists
            if not keyring.get_password(self.service_name, keyring_key):
                return False

            # Delete the key
            keyring.delete_password(self.service_name, keyring_key)

            # Update the index
            self._update_index(key_type, key_id, add=False)

            return True
        except Exception as e:
            logger.error(f"Error deleting key from keyring: {e}")
            return False

    def list_keys(self, key_type: Optional[KeyType] = None) -> List[str]:
        """
        List available keys of a specific type or all keys.

        Args:
            key_type: Optional type of keys to list, if None lists all keys

        Returns:
            List[str]: List of key IDs
        """
        try:
            if key_type:
                # Get keys for specific type
                index_key = self._get_index_key(key_type)
                index_data = keyring.get_password(self.service_name, index_key)
                if index_data:
                    key_list = json.loads(index_data)
                    return key_list.get("keys", [])
                return []
            else:
                # Get all keys across all types
                all_keys = []
                for kt in KeyType:
                    index_key = self._get_index_key(kt)
                    index_data = keyring.get_password(self.service_name, index_key)
                    if index_data:
                        key_list = json.loads(index_data)
                        for key_id in key_list.get("keys", []):
                            all_keys.append(f"{kt.value}/{key_id}")
                return all_keys
        except Exception as e:
            logger.error(f"Error listing keys from keyring: {e}")
            return []

    def _update_index(self, key_type: KeyType, key_id: str, add: bool = True) -> None:
        """
        Update the key index for a specific key type.

        Args:
            key_type: Type of the key
            key_id: Identifier for the key
            add: If True, add the key to index; if False, remove it
        """
        try:
            index_key = self._get_index_key(key_type)
            index_data = keyring.get_password(self.service_name, index_key)

            if index_data:
                key_list = json.loads(index_data)
            else:
                key_list = {"keys": []}

            if add:
                if key_id not in key_list["keys"]:
                    key_list["keys"].append(key_id)
            else:
                if key_id in key_list["keys"]:
                    key_list["keys"].remove(key_id)

            # Update the index
            keyring.set_password(self.service_name, index_key, json.dumps(key_list))
        except Exception as e:
            logger.error(f"Error updating key index: {e}")

    def clear_all_keys(self) -> bool:
        """
        Clear all stored keys from the keyring (dangerous operation).

        This method removes all keys associated with this service.

        Returns:
            bool: True if successful, False otherwise
        """
        try:
            # Delete all keys for each key type
            for key_type in KeyType:
                keys = self.list_keys(key_type)
                for key_id in keys:
                    self.delete_key(key_type, key_id)

                # Clear the index for this key type
                index_key = self._get_index_key(key_type)
                try:
                    keyring.delete_password(self.service_name, index_key)
                except Exception as _e:
                    pass  # Ignore if index doesn't exist

            return True
        except Exception as e:
            logger.error(f"Error clearing all keys from keyring: {e}")
            return False

    def backup_keys(self, backup_path: str) -> bool:
        """
        Create a backup of all keys to a file.

        Note: This exports keys from the secure keyring to a file,
        which reduces security. Use with caution.

        Args:
            backup_path: Path to save the backup

        Returns:
            bool: True if successful, False otherwise
        """
        try:
            backup_data = {}

            # Export all keys
            for key_type in KeyType:
                backup_data[key_type.value] = {}
                keys = self.list_keys(key_type)

                for key_id in keys:
                    key = self.load_key(key_type, key_id)
                    if key:
                        backup_data[key_type.value][key_id] = {
                            "data": base64.b64encode(key.data).decode("utf-8"),
                            "metadata": key.metadata,
                        }

            # Write to backup file
            backup_file = Path(backup_path)
            backup_file.parent.mkdir(parents=True, exist_ok=True)

            with open(backup_file, "w") as f:
                json.dump(backup_data, f, indent=2)

            return True
        except Exception as e:
            logger.error(f"Error creating keyring backup: {e}")
            return False

    def restore_keys(self, backup_path: str) -> bool:
        """
        Restore keys from a backup file.

        Args:
            backup_path: Path to the backup file

        Returns:
            bool: True if successful, False otherwise
        """
        try:
            backup_file = Path(backup_path)
            if not backup_file.exists():
                return False

            with open(backup_file, "r") as f:
                backup_data = json.load(f)

            # Restore all keys
            for key_type_str, keys_data in backup_data.items():
                try:
                    key_type = KeyType(key_type_str)
                    for key_id, key_info in keys_data.items():
                        stored_key = StoredKey(
                            key_type=key_type,
                            key_id=key_id,
                            data=base64.b64decode(key_info["data"]),
                            metadata=key_info.get("metadata", {}),
                        )
                        self.save_key(stored_key)
                except ValueError:
                    logger.warning(f"Unknown key type in backup: {key_type_str}")
                    continue

            return True
        except Exception as e:
            logger.error(f"Error restoring keys from backup: {e}")
            return False


class FileSystemStorage(StorageInterface):
    """
    File system implementation of the StorageInterface.

    This class provides a simple file-based storage mechanism for keys and
    session information. In a production environment, this might be replaced
    with a more secure storage solution like a hardware security module (HSM).
    """

    def __init__(self, storage_dir: Optional[str] = None):
        """
        Initialize the file system storage.

        Args:
            storage_dir: Optional directory for storing keys, defaults to PRIVATE_KEY_DIR
        """
        self.storage_dir = storage_dir or PRIVATE_KEY_DIR
        self._ensure_storage_dirs()

    def _ensure_storage_dirs(self) -> None:
        """Create necessary directories for key storage if they don't exist."""
        base_dir = Path(self.storage_dir)
        if not base_dir.exists():
            base_dir.mkdir(parents=True, exist_ok=True)

        # Create subdirectories for each key type
        for key_type in KeyType:
            key_dir = base_dir / key_type.value
            if not key_dir.exists():
                key_dir.mkdir(parents=True, exist_ok=True)

    def _get_key_path(self, key_type: KeyType, key_id: str) -> Path:
        """
        Get the file path for a specific key.

        Args:
            key_type: Type of the key
            key_id: Identifier for the key

        Returns:
            Path: Path object for the key file
        """
        # Sanitize key_id to ensure it's safe for use as a filename
        safe_key_id = key_id.replace("/", "_").replace("\\", "_")
        return Path(self.storage_dir) / key_type.value / f"{safe_key_id}.key"

    def save_key(self, key: StoredKey) -> bool:
        """
        Save a key to the file system.

        Args:
            key: StoredKey object containing the key and its metadata

        Returns:
            bool: True if successful, False otherwise
        """
        try:
            key_path = self._get_key_path(key.key_type, key.key_id)

            # Prepare data structure
            storage_data = {
                "key_type": key.key_type.value,
                "key_id": key.key_id,
                "data": base64.b64encode(key.data).decode("utf-8"),
                "metadata": key.metadata,
            }

            # Write to file
            with open(key_path, "w") as f:
                json.dump(storage_data, f, indent=2)

            return True
        except Exception as e:
            logger.error(f"Error saving key: {e}")
            return False

    def load_key(self, key_type: KeyType, key_id: str) -> Optional[StoredKey]:
        """
        Load a key from the file system.

        Args:
            key_type: Type of key to load
            key_id: Identifier for the key

        Returns:
            Optional[StoredKey]: The stored key if found, None otherwise
        """
        try:
            key_path = self._get_key_path(key_type, key_id)

            if not key_path.exists():
                return None

            with open(key_path, "r") as f:
                storage_data = json.load(f)

            # Convert back to StoredKey
            return StoredKey(
                key_type=KeyType(storage_data["key_type"]),
                key_id=storage_data["key_id"],
                data=base64.b64decode(storage_data["data"]),
                metadata=storage_data.get("metadata", {}),
            )
        except Exception as e:
            logger.error(f"Error loading key: {e}")
            return None

    def delete_key(self, key_type: KeyType, key_id: str) -> bool:
        """
        Delete a key from the file system.

        Args:
            key_type: Type of key to delete
            key_id: Identifier for the key

        Returns:
            bool: True if successfully deleted, False otherwise
        """
        try:
            key_path = self._get_key_path(key_type, key_id)

            if not key_path.exists():
                return False

            os.remove(key_path)
            return True
        except Exception as e:
            logger.error(f"Error deleting key: {e}")
            return False

    def list_keys(self, key_type: Optional[KeyType] = None) -> List[str]:
        """
        List available keys of a specific type or all keys.

        Args:
            key_type: Optional type of keys to list, if None lists all keys

        Returns:
            List[str]: List of key IDs
        """
        result = []
        base_dir = Path(self.storage_dir)

        if key_type:
            # List keys of a specific type
            key_dir = base_dir / key_type.value
            if key_dir.exists():
                for key_file in key_dir.glob("*.key"):
                    result.append(key_file.stem)
        else:
            # List all keys
            for kt in KeyType:
                key_dir = base_dir / kt.value
                if key_dir.exists():
                    for key_file in key_dir.glob("*.key"):
                        result.append(f"{kt.value}/{key_file.stem}")

        return result

    def clear_all_keys(self) -> bool:
        """
        Clear all stored keys (dangerous operation).

        Returns:
            bool: True if successful, False otherwise
        """
        try:
            base_dir = Path(self.storage_dir)
            if base_dir.exists():
                shutil.rmtree(base_dir)
            self._ensure_storage_dirs()
            return True
        except Exception as e:
            logger.error(f"Error clearing keys: {e}")
            return False

    def backup_keys(self, backup_path: str) -> bool:
        """
        Create a backup of all keys.

        Args:
            backup_path: Path to save the backup

        Returns:
            bool: True if successful, False otherwise
        """
        try:
            base_dir = Path(self.storage_dir)
            backup_dir = Path(backup_path)

            if not base_dir.exists():
                return False

            # Remove existing backup if it exists
            if backup_dir.exists():
                shutil.rmtree(backup_dir)

            # Copy storage directory to backup path directly
            shutil.copytree(base_dir, backup_dir)
            return True
        except Exception as e:
            logger.error(f"Error backing up keys: {e}")
            return False

    def restore_keys(self, backup_path: str) -> bool:
        """
        Restore keys from a backup.

        Args:
            backup_path: Path to the backup

        Returns:
            bool: True if successful, False otherwise
        """
        try:
            backup_dir = Path(backup_path)
            if not backup_dir.exists():
                return False

            base_dir = Path(self.storage_dir)

            # Remove existing storage directory if it exists
            if base_dir.exists():
                shutil.rmtree(base_dir)

            # Copy backup directory to storage directory
            shutil.copytree(backup_dir, base_dir)
            return True
        except Exception as e:
            logger.error(f"Error restoring keys: {e}")
            return False


class KeyManager:
    """
    High-level key management interface for the encryption system.

    This class provides application-level key management functionality,
    utilizing the underlying storage interface.
    """

    def __init__(self, storage: Optional[StorageInterface] = None):
        """
        Initialize the key manager.

        Args:
            storage: Storage implementation to use, defaults to FileSystemStorage
        """
        self.storage = storage or FileSystemStorage()

    # Identity key management
    def save_identity_key(self, user_id: str, private_key: Any) -> bool:
        """
        Save an identity private key.

        Args:
            user_id: User identifier
            private_key: Private key object (ed25519.Ed25519PrivateKey or bytes)

        Returns:
            bool: True if successful, False otherwise
        """
        try:
            # Export the private key to bytes
            if isinstance(private_key, ed25519.Ed25519PrivateKey):
                key_bytes = private_key.private_bytes(
                    encoding=serialization.Encoding.Raw,
                    format=serialization.PrivateFormat.Raw,
                    encryption_algorithm=serialization.NoEncryption(),
                )
            elif isinstance(private_key, bytes):
                key_bytes = private_key
            else:
                raise ValueError("Unsupported private key type")

            stored_key = StoredKey(
                key_type=KeyType.IDENTITY,
                key_id=user_id,
                data=key_bytes,
                metadata={"type": "ed25519"},
            )

            return self.storage.save_key(stored_key)
        except Exception as e:
            logger.error(f"Error saving identity key: {e}")
            return False

    def load_identity_key(self, user_id: str) -> Optional[Any]:
        """
        Load an identity private key.

        Args:
            user_id: User identifier

        Returns:
            Optional[Any]: Private key object if found, None otherwise
        """
        stored_key = self.storage.load_key(KeyType.IDENTITY, user_id)
        if not stored_key:
            return None

        try:
            # Reconstruct the private key from bytes
            if stored_key.metadata.get("type") == "ed25519":
                return ed25519.Ed25519PrivateKey.from_private_bytes(stored_key.data)
            else:
                return stored_key.data  # Return raw bytes if type is unknown
        except Exception as e:
            logger.error(f"Error loading identity key: {e}")
            return None

    # Signal session management
    def save_signal_session(self, session_id: str, session_data: bytes) -> bool:
        """
        Save Signal session data.

        Args:
            session_id: Session identifier (typically user_id-recipient_id)
            session_data: Serialized session data

        Returns:
            bool: True if successful, False otherwise
        """
        stored_key = StoredKey(
            key_type=KeyType.SIGNAL_SESSION, key_id=session_id, data=session_data
        )
        return self.storage.save_key(stored_key)

    def load_signal_session(self, session_id: str) -> Optional[bytes]:
        """
        Load Signal session data.

        Args:
            session_id: Session identifier

        Returns:
            Optional[bytes]: Session data if found, None otherwise
        """
        stored_key = self.storage.load_key(KeyType.SIGNAL_SESSION, session_id)
        return stored_key.data if stored_key else None

    def list_signal_sessions(self) -> List[str]:
        """
        List all Signal sessions.

        Returns:
            List[str]: List of session IDs
        """
        return self.storage.list_keys(KeyType.SIGNAL_SESSION)

    # Utility functions now delegate to storage interface
    def clear_all_keys(self) -> bool:
        """
        Clear all stored keys (dangerous operation).

        Returns:
            bool: True if successful, False otherwise
        """
        return self.storage.clear_all_keys()

    def backup_keys(self, backup_path: str) -> bool:
        """
        Create a backup of all keys.

        Args:
            backup_path: Path to save the backup

        Returns:
            bool: True if successful, False otherwise
        """
        return self.storage.backup_keys(backup_path)

    def restore_keys(self, backup_path: str) -> bool:
        """
        Restore keys from a backup.

        Args:
            backup_path: Path to the backup

        Returns:
            bool: True if successful, False otherwise
        """
        return self.storage.restore_keys(backup_path)
