import json
from abc import ABC, abstractmethod
from datetime import datetime
from typing import Any, Dict, List, Optional, Type

import aiosqlite
import redis.asyncio as redis
from pydantic import BaseModel

from src.common.env import (
    NOT_FOUND_MARKER,
    TTL_PREKEY_OBJECT,
    TTL_SESSION_OBJECT,
    TTL_USER_OBJECT,
)
from src.common.logger import logger
from src.common.models import (
    Group,
    GroupChatMessage,
    GroupId,
    GroupMember,
    GroupUserRole,
    MessageContent,
    OneTimePreKeyId,
    OTPKeyStatus,
    PrivateChatMessage,
    SessionToken,
    SignedPreKeyId,
    StoredOneTimePreKey,
    StoredSignedPreKey,
    User,
    UserId,
    UserSession,
)

from ..database import prekey as db_prekey
from ..database import private_chat as db_private_chat
from ..database import session as db_session
from ..database import user as db_user
from ..database.db_init import initialize_database as init_db_tables


class IStorage(ABC):
    """
    Abstract interface for all data storage operations.
    Handlers will interact with this interface, allowing for different
    backend implementations (e.g., direct database, cached database).
    """

    @abstractmethod
    async def initialize(self) -> None:
        """Initialize the storage backend (e.g., create tables, connect to Redis)."""
        pass

    @abstractmethod
    async def close(self) -> None:
        """Clean up resources (e.g., close connections)."""
        pass

    # --- User Operations ---
    @abstractmethod
    async def create_user(
        self,
        username: str,
        password: str,
        b64_identity_public_key: Optional[str] = None,
    ) -> Optional[User]:
        """
        Create a new user with the given username and password.

        Args:
            username: The unique username for the user
            password: The plaintext password to be hashed and stored
            b64_identity_public_key: Optional Base64 encoded Ed25519 identity public key

        Returns:
            User model if successful, None otherwise
        """
        pass

    @abstractmethod
    async def get_user_by_username(self, username: str) -> Optional[User]:
        """
        Retrieve a user by their username.

        Args:
            username: The username to look up

        Returns:
            User model if found, None otherwise
        """
        pass

    @abstractmethod
    async def get_user_by_user_id(self, user_id: UserId) -> Optional[User]:
        """
        Retrieve a user by their user_id.

        Args:
            user_id: The user_id to look up

        Returns:
            User model if found, None otherwise
        """
        pass

    @abstractmethod
    async def get_all_users(self) -> List[User]:
        """
        Retrieve all registered users from the database.

        Returns:
            List of User models for all registered users
        """
        pass

    @abstractmethod
    async def verify_user_credentials(
        self, username: str, password: str
    ) -> Optional[User]:
        """
        Verify user credentials and return the user if valid.

        Args:
            username: The username to verify
            password: The plaintext password to check against stored hash

        Returns:
            User model if credentials are valid, None otherwise
        """
        pass

    @abstractmethod
    async def update_user_last_login(self, user_id: UserId) -> bool:
        """
        Update the last_login_at timestamp for a user.

        Args:
            user_id: The user_id of the user to update

        Returns:
            True if successful, False otherwise
        """
        pass

    @abstractmethod
    async def update_user_identity_public_key(
        self, user_id: UserId, b64_identity_public_key: str
    ) -> bool:
        """
        Update the identity public key for a user.

        Args:
            user_id: The user_id of the user to update
            b64_identity_public_key: Base64 encoded Ed25519 identity public key

        Returns:
            True if successful, False otherwise
        """
        pass

    @abstractmethod
    async def get_users_by_ids(self, user_ids: List[UserId]) -> List[User]:
        """
        Retrieve multiple users by their user_ids.

        Args:
            user_ids: List of user_ids to retrieve

        Returns:
            List of User models for the found users
        """
        pass

    # --- Session Operations ---
    @abstractmethod
    async def create_user_session(
        self, user_id: UserId, token: Optional[SessionToken] = None
    ) -> Optional[UserSession]:
        """
        Create a new session for a user.

        Args:
            user_id: The user_id to create a session for
            token: Optional token to use (generated if not provided)

        Returns:
            UserSession model if successful, None otherwise
        """
        pass

    @abstractmethod
    async def get_session_by_token(self, token: SessionToken) -> Optional[UserSession]:
        """
        Retrieve a session by its token.

        Args:
            token: The session token to look up

        Returns:
            UserSession model if found, None otherwise
        """
        pass

    @abstractmethod
    async def delete_session(self, token: SessionToken) -> bool:
        """
        Delete a session by its token.

        Args:
            token: The session token to delete

        Returns:
            True if successful, False otherwise
        """
        pass

    # --- Signed Pre-Key Operations ---
    @abstractmethod
    async def create_signed_pre_key(
        self,
        user_id: UserId,
        key_id: SignedPreKeyId,
        b64_public_key: str,
        signature: str,
    ) -> Optional[StoredSignedPreKey]:
        """
        Create a new signed pre-key for a user.

        Args:
            user_id: User ID owning this key
            key_id: Client-generated ID for this signed pre-key
            b64_public_key: Base64 encoded X25519 public key
            signature: Base64 encoded signature of public key by user's identity key

        Returns:
            StoredSignedPreKey model if successful, None otherwise
        """
        pass

    @abstractmethod
    async def get_signed_pre_key_by_user_id(
        self, user_id: UserId
    ) -> Optional[StoredSignedPreKey]:
        """
        Retrieve the most recent signed pre-key for a user.

        Args:
            user_id: User ID to look up

        Returns:
            StoredSignedPreKey model if found, None otherwise
        """
        pass

    @abstractmethod
    async def get_signed_pre_key_by_key_id(
        self, user_id: UserId, key_id: SignedPreKeyId
    ) -> Optional[StoredSignedPreKey]:
        """
        Retrieve a specific signed pre-key by user_id and key_id.

        Args:
            user_id: User ID owning the key
            key_id: The specific key ID to retrieve

        Returns:
            StoredSignedPreKey model if found, None otherwise
        """
        pass

    @abstractmethod
    async def delete_signed_pre_key(
        self, user_id: UserId, key_id: SignedPreKeyId
    ) -> bool:
        """
        Delete a signed pre-key.

        Args:
            user_id: User ID owning the key
            key_id: The key ID to delete

        Returns:
            True if successful, False otherwise
        """
        pass

    # --- One-Time Pre-Key Operations ---
    @abstractmethod
    async def create_one_time_pre_key(
        self,
        user_id: UserId,
        key_id: OneTimePreKeyId,
        b64_public_key: str,
    ) -> Optional[StoredOneTimePreKey]:
        """
        Create a new one-time pre-key for a user.

        Args:
            user_id: User ID owning this key
            key_id: Client-generated ID for this one-time pre-key
            b64_public_key: Base64 encoded X25519 public key

        Returns:
            StoredOneTimePreKey model if successful, None otherwise
        """
        pass

    @abstractmethod
    async def create_one_time_pre_keys_batch(
        self,
        user_id: UserId,
        keys: List[tuple[OneTimePreKeyId, str]],
    ) -> List[StoredOneTimePreKey]:
        """
        Create multiple one-time pre-keys in a single transaction.

        Args:
            user_id: User ID owning these keys
            keys: List of tuples containing (key_id, b64_public_key)

        Returns:
            List of StoredOneTimePreKey models that were successfully created
        """
        pass

    @abstractmethod
    async def get_active_one_time_pre_key(
        self, user_id: UserId
    ) -> Optional[StoredOneTimePreKey]:
        """
        Retrieve and mark as used an active one-time pre-key for a user.

        Args:
            user_id: User ID to look up

        Returns:
            StoredOneTimePreKey model if found, None otherwise
        """
        pass

    @abstractmethod
    async def get_one_time_pre_keys_by_user_id(
        self, user_id: UserId, status: Optional[OTPKeyStatus] = None
    ) -> List[StoredOneTimePreKey]:
        """
        Retrieve all one-time pre-keys for a user, optionally filtered by status.

        Args:
            user_id: User ID to look up
            status: Optional status filter

        Returns:
            List of StoredOneTimePreKey models
        """
        pass

    @abstractmethod
    async def count_active_one_time_pre_keys(self, user_id: UserId) -> int:
        """
        Count the number of active one-time pre-keys for a user.

        Args:
            user_id: User ID to count keys for

        Returns:
            Number of active one-time pre-keys
        """
        pass

    @abstractmethod
    async def delete_used_one_time_pre_keys(self, user_id: UserId) -> int:
        """
        Delete all used one-time pre-keys for a user.

        Args:
            user_id: User ID to clean up keys for

        Returns:
            Number of keys deleted
        """
        pass

    # --- Private Chat Operations ---
    @abstractmethod
    async def create_private_chat_message(
        self,
        sender_user_id: UserId,
        recipient_user_id: UserId,
        content: MessageContent,
        message_id: Optional[str] = None,
    ) -> Optional[PrivateChatMessage]:
        """
        Create a new private chat message.

        Args:
            sender_user_id: User ID of the sender
            recipient_user_id: User ID of the recipient
            content: Message content
            message_id: Optional message ID (generated if not provided)

        Returns:
            PrivateChatMessage model if successful, None otherwise
        """
        pass

    @abstractmethod
    async def get_private_chat_message_by_id(
        self, message_id: str
    ) -> Optional[PrivateChatMessage]:
        """
        Retrieve a private chat message by its message ID.

        Args:
            message_id: Message ID to look up

        Returns:
            PrivateChatMessage model if found, None otherwise
        """
        pass

    @abstractmethod
    async def recall_private_chat_message(
        self, message_id: str, user_id: UserId
    ) -> bool:
        """
        Recall a private chat message (mark as recalled).

        Args:
            message_id: Message ID to recall
            user_id: User ID requesting the recall (must be the sender)

        Returns:
            True if successful, False otherwise
        """
        pass

    @abstractmethod
    async def get_private_chat_messages_between_users(
        self,
        user_id1: UserId,
        user_id2: UserId,
        limit: Optional[int] = None,
        offset: Optional[int] = None,
        before_timestamp: Optional[datetime] = None,
    ) -> List[PrivateChatMessage]:
        """
        Retrieve private chat messages between two users.

        Args:
            user_id1: First user ID
            user_id2: Second user ID
            limit: Optional limit on number of messages returned
            offset: Optional offset for pagination
            before_timestamp: Optional timestamp to get messages before this time

        Returns:
            List of PrivateChatMessage models
        """
        pass

    @abstractmethod
    async def get_private_chat_messages_for_user(
        self,
        user_id: UserId,
        limit: Optional[int] = None,
        offset: Optional[int] = None,
        before_timestamp: Optional[datetime] = None,
    ) -> List[PrivateChatMessage]:
        """
        Retrieve all private chat messages for a user (sent or received).

        Args:
            user_id: User ID to get messages for
            limit: Optional limit on number of messages returned
            offset: Optional offset for pagination
            before_timestamp: Optional timestamp to get messages before this time

        Returns:
            List of PrivateChatMessage models
        """
        pass

    @abstractmethod
    async def delete_private_chat_message(self, message_id: str) -> bool:
        """
        Delete a private chat message by its message ID.

        Args:
            message_id: Message ID to delete

        Returns:
            True if successful, False otherwise
        """
        pass

    @abstractmethod
    async def count_private_chat_messages_between_users(
        self, user_id1: UserId, user_id2: UserId
    ) -> int:
        """
        Count the number of private chat messages between two users.

        Args:
            user_id1: First user ID
            user_id2: Second user ID

        Returns:
            Number of messages between the users
        """
        pass

    @abstractmethod
    async def get_recent_conversations_for_user(
        self, user_id: UserId, limit: Optional[int] = None
    ) -> List[dict]:
        """
        Get recent conversations for a user with the last message in each conversation.

        Args:
            user_id: User ID to get conversations for
            limit: Optional limit on number of conversations returned

        Returns:
            List of dictionaries containing conversation info with last message
        """
        pass

    # --- Group Operations ---
    @abstractmethod
    async def create_group(
        self,
        group_name: str,
        creator_user_id: UserId,
        group_description: Optional[str] = None,
    ) -> Optional[Group]:
        """
        Create a new group with the given name and creator.

        Args:
            group_name: Name of the group
            creator_user_id: User ID of the group creator
            group_description: Optional description of the group

        Returns:
            Group model if successful, None otherwise
        """
        pass

    @abstractmethod
    async def get_group_by_id(self, group_id: GroupId) -> Optional[Group]:
        """
        Retrieve a group by its group_id.

        Args:
            group_id: Group ID to look up

        Returns:
            Group model if found, None otherwise
        """
        pass

    @abstractmethod
    async def update_group_info(
        self,
        group_id: GroupId,
        group_name: Optional[str] = None,
        group_description: Optional[str] = None,
    ) -> bool:
        """
        Update group information.

        Args:
            group_id: Group ID to update
            group_name: New group name (if provided)
            group_description: New group description (if provided)

        Returns:
            True if successful, False otherwise
        """
        pass

    @abstractmethod
    async def get_groups_for_user(self, user_id: UserId) -> List[dict]:
        """
        Get all groups that a user is a member of with basic info.

        Args:
            user_id: User ID to get groups for

        Returns:
            List of dictionaries containing group info
        """
        pass

    @abstractmethod
    async def get_all_groups(self) -> List[dict]:
        """
        Get all groups on the server with basic info.

        Returns:
            List of dictionaries containing group info
        """
        pass

    # --- Group Member Operations ---
    @abstractmethod
    async def add_group_member(
        self, group_id: GroupId, user_id: UserId, role: Optional[GroupUserRole] = None
    ) -> Optional[GroupMember]:
        """
        Add a user to a group.

        Args:
            group_id: Group ID to add user to
            user_id: User ID to add
            role: Optional role for the user in the group (defaults to MEMBER or ADMIN if creator)

        Returns:
            GroupMember model if successful, None otherwise
        """
        pass

    @abstractmethod
    async def remove_group_member(self, group_id: GroupId, user_id: UserId) -> bool:
        """
        Remove a user from a group.

        Args:
            group_id: Group ID to remove user from
            user_id: User ID to remove

        Returns:
            True if successful, False otherwise
        """
        pass

    @abstractmethod
    async def is_user_in_group(self, group_id: GroupId, user_id: UserId) -> bool:
        """
        Check if a user is a member of a group.

        Args:
            group_id: Group ID to check
            user_id: User ID to check

        Returns:
            True if user is in group, False otherwise
        """
        pass

    @abstractmethod
    async def get_group_members(self, group_id: GroupId) -> List[GroupMember]:
        """
        Get all members of a group.

        Args:
            group_id: Group ID to get members for

        Returns:
            List of GroupMember models
        """
        pass

    # --- Group Chat Message Operations ---
    @abstractmethod
    async def create_group_chat_message(
        self,
        group_id: GroupId,
        sender_user_id: UserId,
        content: str,
        message_id: Optional[str] = None,
    ) -> Optional[GroupChatMessage]:
        """
        Create a new group chat message.

        Args:
            group_id: Group ID where the message is sent
            sender_user_id: User ID of the sender
            content: Text content of the message
            message_id: Optional message ID (generated if not provided)

        Returns:
            GroupChatMessage model if successful, None otherwise
        """
        pass

    @abstractmethod
    async def get_group_chat_message_by_id(
        self, message_id: str
    ) -> Optional[GroupChatMessage]:
        """
        Retrieve a group chat message by its message ID.

        Args:
            message_id: Message ID to look up

        Returns:
            GroupChatMessage model if found, None otherwise
        """
        pass

    @abstractmethod
    async def recall_group_chat_message(self, message_id: str, user_id: UserId) -> bool:
        """
        Recall a group chat message (mark as recalled).

        Args:
            message_id: Message ID to recall
            user_id: User ID requesting the recall (must be the sender)

        Returns:
            True if successful, False otherwise
        """
        pass

    @abstractmethod
    async def get_group_chat_messages(
        self,
        group_id: GroupId,
        limit: Optional[int] = None,
        offset: Optional[int] = None,
        before_timestamp: Optional[datetime] = None,
    ) -> List[GroupChatMessage]:
        """
        Retrieve group chat messages for a group.

        Args:
            group_id: Group ID to get messages for
            limit: Optional limit on number of messages returned
            offset: Optional offset for pagination
            before_timestamp: Optional timestamp to get messages before this time

        Returns:
            List of GroupChatMessage models
        """
        pass


class DatabaseStorageService(IStorage):
    """
    Concrete implementation of IStorage using SQLite database.
    """

    def __init__(self, db_path: str):
        """
        Initialize the storage service with the database path.

        Args:
            db_path: Path to the SQLite database file
        """
        self.db_path = db_path

    async def initialize(self) -> None:
        """Initialize database tables and structure."""
        try:
            await init_db_tables(self.db_path)
            logger.info(f"Database initialized at {self.db_path}")
        except Exception as e:
            logger.error(f"Error initializing database: {str(e)}")
            raise

    async def close(self) -> None:
        """Clean up resources."""
        # For aiosqlite, connections are managed per operation
        pass

    # --- User Operations ---
    async def create_user(
        self,
        username: str,
        password: str,
        b64_identity_public_key: Optional[str] = None,
    ) -> Optional[User]:
        """Create a new user with the given username and password."""
        try:
            async with aiosqlite.connect(self.db_path) as db:
                return await db_user.create_user(
                    db, username, password, b64_identity_public_key
                )
        except Exception as e:
            logger.error(f"Error creating user {username}: {str(e)}")
            return None

    async def get_user_by_username(self, username: str) -> Optional[User]:
        """Retrieve a user by their username."""
        try:
            async with aiosqlite.connect(self.db_path) as db:
                return await db_user.get_user_by_username(db, username)
        except Exception as e:
            logger.error(f"Error getting user by username {username}: {str(e)}")
            return None

    async def get_user_by_user_id(self, user_id: UserId) -> Optional[User]:
        """Retrieve a user by their user_id."""
        try:
            async with aiosqlite.connect(self.db_path) as db:
                return await db_user.get_user_by_user_id(db, str(user_id))
        except Exception as e:
            logger.error(f"Error getting user by ID {user_id}: {str(e)}")
            return None

    async def get_all_users(self) -> List[User]:
        """Retrieve all registered users from the database."""
        try:
            async with aiosqlite.connect(self.db_path) as db:
                return await db_user.get_all_users(db)
        except Exception as e:
            logger.error(f"Error getting all users: {str(e)}")
            return []

    async def verify_user_credentials(
        self, username: str, password: str
    ) -> Optional[User]:
        """Verify user credentials and return the user if valid."""
        try:
            async with aiosqlite.connect(self.db_path) as db:
                return await db_user.verify_password(db, username, password)
        except Exception as e:
            logger.error(f"Error verifying credentials for {username}: {str(e)}")
            return None

    async def update_user_last_login(self, user_id: UserId) -> bool:
        """Update the last_login_at timestamp for a user."""
        try:
            async with aiosqlite.connect(self.db_path) as db:
                return await db_user.update_user_last_login(db, str(user_id))
        except Exception as e:
            logger.error(f"Error updating last login for user {user_id}: {str(e)}")
            return False

    async def update_user_identity_public_key(
        self, user_id: UserId, b64_identity_public_key: str
    ) -> bool:
        """Update the identity public key for a user."""
        try:
            async with aiosqlite.connect(self.db_path) as db:
                return await db_user.update_user_identity_public_key(
                    db, str(user_id), b64_identity_public_key
                )
        except Exception as e:
            logger.error(
                f"Error updating identity public key for user {user_id}: {str(e)}"
            )
            return False

    async def get_users_by_ids(self, user_ids: List[UserId]) -> List[User]:
        """Retrieve multiple users by their user_ids."""
        try:
            async with aiosqlite.connect(self.db_path) as db:
                # Convert UserId to str for database functions
                str_user_ids = [str(user_id) for user_id in user_ids]
                return await db_user.get_users_by_ids(db, str_user_ids)
        except Exception as e:
            logger.error(f"Error getting users by IDs {user_ids}: {str(e)}")
            return []

    # --- Session Operations ---
    async def create_user_session(
        self,
        user_id: UserId,
        token: Optional[SessionToken] = None,
    ) -> Optional[UserSession]:
        """Create a new session for a user."""
        try:
            async with aiosqlite.connect(self.db_path) as db:
                return await db_session.create_session(
                    db,
                    str(user_id),
                    str(token) if token else None,
                )
        except Exception as e:
            logger.error(f"Error creating session for user {user_id}: {str(e)}")
            return None

    async def get_session_by_token(self, token: SessionToken) -> Optional[UserSession]:
        """Retrieve a session by its token."""
        try:
            async with aiosqlite.connect(self.db_path) as db:
                return await db_session.get_session_by_token(db, str(token))
        except Exception as e:
            logger.error(f"Error retrieving session by token: {str(e)}")
            return None

    async def delete_session(self, token: SessionToken) -> bool:
        """Delete a session by its token."""
        try:
            async with aiosqlite.connect(self.db_path) as db:
                return await db_session.delete_session(db, str(token))
        except Exception as e:
            logger.error(f"Error deleting session: {str(e)}")
            return False

    # --- Signed Pre-Key Operations ---
    async def create_signed_pre_key(
        self,
        user_id: UserId,
        key_id: SignedPreKeyId,
        b64_public_key: str,
        signature: str,
    ) -> Optional[StoredSignedPreKey]:
        """Create a new signed pre-key for a user."""
        try:
            async with aiosqlite.connect(self.db_path) as db:
                return await db_prekey.create_signed_pre_key(
                    db, user_id, key_id, b64_public_key, signature
                )
        except Exception as e:
            logger.error(f"Error creating signed pre-key for user {user_id}: {str(e)}")
            return None

    async def get_signed_pre_key_by_user_id(
        self, user_id: UserId
    ) -> Optional[StoredSignedPreKey]:
        """Retrieve the most recent signed pre-key for a user."""
        try:
            async with aiosqlite.connect(self.db_path) as db:
                return await db_prekey.get_signed_pre_key_by_user_id(db, user_id)
        except Exception as e:
            logger.error(f"Error getting signed pre-key for user {user_id}: {str(e)}")
            return None

    async def get_signed_pre_key_by_key_id(
        self, user_id: UserId, key_id: SignedPreKeyId
    ) -> Optional[StoredSignedPreKey]:
        """Retrieve a specific signed pre-key by user_id and key_id."""
        try:
            async with aiosqlite.connect(self.db_path) as db:
                return await db_prekey.get_signed_pre_key_by_key_id(db, user_id, key_id)
        except Exception as e:
            logger.error(
                f"Error getting signed pre-key {key_id} for user {user_id}: {str(e)}"
            )
            return None

    async def delete_signed_pre_key(
        self, user_id: UserId, key_id: SignedPreKeyId
    ) -> bool:
        """Delete a signed pre-key."""
        try:
            async with aiosqlite.connect(self.db_path) as db:
                return await db_prekey.delete_signed_pre_key(db, user_id, key_id)
        except Exception as e:
            logger.error(
                f"Error deleting signed pre-key {key_id} for user {user_id}: {str(e)}"
            )
            return False

    # --- One-Time Pre-Key Operations ---
    async def create_one_time_pre_key(
        self,
        user_id: UserId,
        key_id: OneTimePreKeyId,
        b64_public_key: str,
    ) -> Optional[StoredOneTimePreKey]:
        """Create a new one-time pre-key for a user."""
        try:
            async with aiosqlite.connect(self.db_path) as db:
                return await db_prekey.create_one_time_pre_key(
                    db, user_id, key_id, b64_public_key
                )
        except Exception as e:
            logger.error(
                f"Error creating one-time pre-key for user {user_id}: {str(e)}"
            )
            return None

    async def create_one_time_pre_keys_batch(
        self,
        user_id: UserId,
        keys: List[tuple[OneTimePreKeyId, str]],
    ) -> List[StoredOneTimePreKey]:
        """Create multiple one-time pre-keys in a single transaction."""
        try:
            async with aiosqlite.connect(self.db_path) as db:
                return await db_prekey.create_one_time_pre_keys_batch(db, user_id, keys)
        except Exception as e:
            logger.error(
                f"Error creating one-time pre-keys batch for user {user_id}: {str(e)}"
            )
            return []

    async def get_active_one_time_pre_key(
        self, user_id: UserId
    ) -> Optional[StoredOneTimePreKey]:
        """Retrieve and mark as used an active one-time pre-key for a user."""
        try:
            async with aiosqlite.connect(self.db_path) as db:
                return await db_prekey.get_active_one_time_pre_key(db, user_id)
        except Exception as e:
            logger.error(
                f"Error getting active one-time pre-key for user {user_id}: {str(e)}"
            )
            return None

    async def get_one_time_pre_keys_by_user_id(
        self, user_id: UserId, status: Optional[OTPKeyStatus] = None
    ) -> List[StoredOneTimePreKey]:
        """Retrieve all one-time pre-keys for a user, optionally filtered by status."""
        try:
            async with aiosqlite.connect(self.db_path) as db:
                return await db_prekey.get_one_time_pre_keys_by_user_id(
                    db, user_id, status
                )
        except Exception as e:
            logger.error(
                f"Error getting one-time pre-keys for user {user_id}: {str(e)}"
            )
            return []

    async def count_active_one_time_pre_keys(self, user_id: UserId) -> int:
        """Count the number of active one-time pre-keys for a user."""
        try:
            async with aiosqlite.connect(self.db_path) as db:
                return await db_prekey.count_active_one_time_pre_keys(db, user_id)
        except Exception as e:
            logger.error(
                f"Error counting one-time pre-keys for user {user_id}: {str(e)}"
            )
            return 0

    async def delete_used_one_time_pre_keys(self, user_id: UserId) -> int:
        """Delete all used one-time pre-keys for a user."""
        try:
            async with aiosqlite.connect(self.db_path) as db:
                return await db_prekey.delete_used_one_time_pre_keys(db, user_id)
        except Exception as e:
            logger.error(
                f"Error deleting used one-time pre-keys for user {user_id}: {str(e)}"
            )
            return 0

    # --- Private Chat Operations ---
    async def create_private_chat_message(
        self,
        sender_user_id: UserId,
        recipient_user_id: UserId,
        content: MessageContent,
        message_id: Optional[str] = None,
    ) -> Optional[PrivateChatMessage]:
        """
        Create a new private chat message.

        Args:
            sender_user_id: User ID of the sender
            recipient_user_id: User ID of the recipient
            content: Message content
            message_id: Optional message ID (generated if not provided)

        Returns:
            PrivateChatMessage model if successful, None otherwise
        """
        try:
            async with aiosqlite.connect(self.db_path) as db:
                return await db_private_chat.create_private_chat_message(
                    db, sender_user_id, recipient_user_id, content, message_id
                )
        except Exception as e:
            logger.error(f"Error creating private chat message: {str(e)}")
            return None

    async def get_private_chat_message_by_id(
        self, message_id: str
    ) -> Optional[PrivateChatMessage]:
        """
        Retrieve a private chat message by its message ID.

        Args:
            message_id: Message ID to look up

        Returns:
            PrivateChatMessage model if found, None otherwise
        """
        try:
            async with aiosqlite.connect(self.db_path) as db:
                return await db_private_chat.get_private_chat_message_by_id(
                    db, message_id
                )
        except Exception as e:
            logger.error(f"Error getting private chat message by ID: {str(e)}")
            return None

    async def recall_private_chat_message(
        self, message_id: str, user_id: UserId
    ) -> bool:
        """Recall a private chat message (mark as recalled)."""
        try:
            async with aiosqlite.connect(self.db_path) as db:
                return await db_private_chat.recall_private_chat_message(
                    db, message_id, user_id
                )
        except Exception as e:
            logger.error(f"Error recalling private chat message {message_id}: {str(e)}")
            return False

    async def get_private_chat_messages_between_users(
        self,
        user_id1: UserId,
        user_id2: UserId,
        limit: Optional[int] = None,
        offset: Optional[int] = None,
        before_timestamp: Optional[datetime] = None,
    ) -> List[PrivateChatMessage]:
        """
        Retrieve private chat messages between two users.

        Args:
            user_id1: First user ID
            user_id2: Second user ID
            limit: Optional limit on number of messages returned
            offset: Optional offset for pagination
            before_timestamp: Optional timestamp to get messages before this time

        Returns:
            List of PrivateChatMessage models
        """
        try:
            async with aiosqlite.connect(self.db_path) as db:
                return await db_private_chat.get_private_chat_messages_between_users(
                    db, user_id1, user_id2, limit, offset, before_timestamp
                )
        except Exception as e:
            logger.error(f"Error getting private chat messages between users: {str(e)}")
            return []

    async def get_private_chat_messages_for_user(
        self,
        user_id: UserId,
        limit: Optional[int] = None,
        offset: Optional[int] = None,
        before_timestamp: Optional[datetime] = None,
    ) -> List[PrivateChatMessage]:
        """
        Retrieve all private chat messages for a user (sent or received).

        Args:
            user_id: User ID to get messages for
            limit: Optional limit on number of messages returned
            offset: Optional offset for pagination
            before_timestamp: Optional timestamp to get messages before this time

        Returns:
            List of PrivateChatMessage models
        """
        try:
            async with aiosqlite.connect(self.db_path) as db:
                return await db_private_chat.get_private_chat_messages_for_user(
                    db, user_id, limit, offset, before_timestamp
                )
        except Exception as e:
            logger.error(f"Error getting private chat messages for user: {str(e)}")
            return []

    async def delete_private_chat_message(self, message_id: str) -> bool:
        """
        Delete a private chat message by its message ID.

        Args:
            message_id: Message ID to delete

        Returns:
            True if successful, False otherwise
        """
        try:
            async with aiosqlite.connect(self.db_path) as db:
                return await db_private_chat.delete_private_chat_message(db, message_id)
        except Exception as e:
            logger.error(f"Error deleting private chat message: {str(e)}")
            return False

    async def count_private_chat_messages_between_users(
        self, user_id1: UserId, user_id2: UserId
    ) -> int:
        """
        Count the number of private chat messages between two users.

        Args:
            user_id1: First user ID
            user_id2: Second user ID

        Returns:
            Number of messages between the users
        """
        try:
            async with aiosqlite.connect(self.db_path) as db:
                return await db_private_chat.count_private_chat_messages_between_users(
                    db, user_id1, user_id2
                )
        except Exception as e:
            logger.error(
                f"Error counting private chat messages between users: {str(e)}"
            )
            return 0

    async def get_recent_conversations_for_user(
        self, user_id: UserId, limit: Optional[int] = None
    ) -> List[dict]:
        """
        Get recent conversations for a user with the last message in each conversation.

        Args:
            user_id: User ID to get conversations for
            limit: Optional limit on number of conversations returned

        Returns:
            List of dictionaries containing conversation info with last message
        """
        try:
            async with aiosqlite.connect(self.db_path) as db:
                return await db_private_chat.get_recent_conversations_for_user(
                    db, user_id, limit
                )
        except Exception as e:
            logger.error(f"Error getting recent conversations for user: {str(e)}")
            return []

    # --- Group Operations ---
    async def create_group(
        self,
        group_name: str,
        creator_user_id: UserId,
        group_description: Optional[str] = None,
    ) -> Optional[Group]:
        """
        Create a new group with the given name and creator.

        Args:
            group_name: Name of the group
            creator_user_id: User ID of the group creator
            group_description: Optional description of the group

        Returns:
            Group model if successful, None otherwise
        """
        try:
            async with aiosqlite.connect(self.db_path) as db:
                from .group import create_group

                return await create_group(
                    db, group_name, creator_user_id, group_description
                )
        except Exception as e:
            logger.error(f"Error creating group: {str(e)}")
            return None

    async def get_group_by_id(self, group_id: GroupId) -> Optional[Group]:
        """
        Retrieve a group by its group_id.

        Args:
            group_id: Group ID to look up

        Returns:
            Group model if found, None otherwise
        """
        try:
            async with aiosqlite.connect(self.db_path) as db:
                from .group import get_group_by_id

                return await get_group_by_id(db, group_id)
        except Exception as e:
            logger.error(f"Error getting group by ID {group_id}: {str(e)}")
            return None

    async def update_group_info(
        self,
        group_id: GroupId,
        group_name: Optional[str] = None,
        group_description: Optional[str] = None,
    ) -> bool:
        """
        Update group information.

        Args:
            group_id: Group ID to update
            group_name: New group name (if provided)
            group_description: New group description (if provided)

        Returns:
            True if successful, False otherwise
        """
        try:
            async with aiosqlite.connect(self.db_path) as db:
                from .group import update_group_info

                return await update_group_info(
                    db, group_id, group_name, group_description
                )
        except Exception as e:
            logger.error(f"Error updating group {group_id}: {str(e)}")
            return False

    async def get_groups_for_user(self, user_id: UserId) -> List[dict]:
        """
        Get all groups that a user is a member of with basic info.

        Args:
            user_id: User ID to get groups for

        Returns:
            List of dictionaries containing group info
        """
        try:
            async with aiosqlite.connect(self.db_path) as db:
                from .group import get_groups_for_user

                return await get_groups_for_user(db, user_id)
        except Exception as e:
            logger.error(f"Error getting groups for user {user_id}: {str(e)}")
            return []

    async def get_all_groups(self) -> List[dict]:
        """
        Get all groups on the server with basic info.

        Returns:
            List of dictionaries containing group info
        """
        try:
            async with aiosqlite.connect(self.db_path) as db:
                from .group import get_all_groups

                return await get_all_groups(db)
        except Exception as e:
            logger.error(f"Error getting all groups: {str(e)}")
            return []

    # --- Group Member Operations ---
    async def add_group_member(
        self, group_id: GroupId, user_id: UserId, role: Optional[GroupUserRole] = None
    ) -> Optional[GroupMember]:
        """
        Add a user to a group.

        Args:
            group_id: Group ID to add user to
            user_id: User ID to add
            role: Optional role for the user in the group (defaults to MEMBER or ADMIN if creator)

        Returns:
            GroupMember model if successful, None otherwise
        """
        try:
            async with aiosqlite.connect(self.db_path) as db:
                from .group import add_group_member

                return await add_group_member(db, group_id, user_id, role)
        except Exception as e:
            logger.error(f"Error adding user {user_id} to group {group_id}: {str(e)}")
            return None

    async def remove_group_member(self, group_id: GroupId, user_id: UserId) -> bool:
        """
        Remove a user from a group.

        Args:
            group_id: Group ID to remove user from
            user_id: User ID to remove

        Returns:
            True if successful, False otherwise
        """
        try:
            async with aiosqlite.connect(self.db_path) as db:
                from .group import remove_group_member

                return await remove_group_member(db, group_id, user_id)
        except Exception as e:
            logger.error(
                f"Error removing user {user_id} from group {group_id}: {str(e)}"
            )
            return False

    async def is_user_in_group(self, group_id: GroupId, user_id: UserId) -> bool:
        """
        Check if a user is a member of a group.

        Args:
            group_id: Group ID to check
            user_id: User ID to check

        Returns:
            True if user is in group, False otherwise
        """
        try:
            async with aiosqlite.connect(self.db_path) as db:
                from .group import is_user_in_group

                return await is_user_in_group(db, group_id, user_id)
        except Exception as e:
            logger.error(f"Error checking user {user_id} in group {group_id}: {str(e)}")
            return False

    async def get_group_members(self, group_id: GroupId) -> List[GroupMember]:
        """
        Get all members of a group.

        Args:
            group_id: Group ID to get members for

        Returns:
            List of GroupMember models
        """
        try:
            async with aiosqlite.connect(self.db_path) as db:
                from .group import get_group_members

                return await get_group_members(db, group_id)
        except Exception as e:
            logger.error(f"Error getting members for group {group_id}: {str(e)}")
            return []

    # --- Group Chat Message Operations ---
    async def create_group_chat_message(
        self,
        group_id: GroupId,
        sender_user_id: UserId,
        content: str,
        message_id: Optional[str] = None,
    ) -> Optional[GroupChatMessage]:
        """
        Create a new group chat message.

        Args:
            group_id: Group ID where the message is sent
            sender_user_id: User ID of the sender
            content: Text content of the message
            message_id: Optional message ID (generated if not provided)

        Returns:
            GroupChatMessage model if successful, None otherwise
        """
        try:
            async with aiosqlite.connect(self.db_path) as db:
                from .group import create_group_chat_message

                return await create_group_chat_message(
                    db, group_id, sender_user_id, content, message_id
                )
        except Exception as e:
            logger.error(f"Error creating group chat message: {str(e)}")
            return None

    async def get_group_chat_message_by_id(
        self, message_id: str
    ) -> Optional[GroupChatMessage]:
        """
        Retrieve a group chat message by its message ID.

        Args:
            message_id: Message ID to look up

        Returns:
            GroupChatMessage model if found, None otherwise
        """
        try:
            async with aiosqlite.connect(self.db_path) as db:
                from .group import get_group_chat_message_by_id

                return await get_group_chat_message_by_id(db, message_id)
        except Exception as e:
            logger.error(
                f"Error getting group chat message by ID {message_id}: {str(e)}"
            )
            return None

    async def recall_group_chat_message(self, message_id: str, user_id: UserId) -> bool:
        """
        Recall a group chat message (mark as recalled).

        Args:
            message_id: Message ID to recall
            user_id: User ID requesting the recall (must be the sender)

        Returns:
            True if successful, False otherwise
        """
        try:
            async with aiosqlite.connect(self.db_path) as db:
                from .group import recall_group_chat_message

                return await recall_group_chat_message(db, message_id, user_id)
        except Exception as e:
            logger.error(f"Error recalling group chat message {message_id}: {str(e)}")
            return False

    async def get_group_chat_messages(
        self,
        group_id: GroupId,
        limit: Optional[int] = None,
        offset: Optional[int] = None,
        before_timestamp: Optional[datetime] = None,
    ) -> List[GroupChatMessage]:
        """
        Retrieve group chat messages for a group.

        Args:
            group_id: Group ID to get messages for
            limit: Optional limit on number of messages returned
            offset: Optional offset for pagination
            before_timestamp: Optional timestamp to get messages before this time

        Returns:
            List of GroupChatMessage models
        """
        try:
            async with aiosqlite.connect(self.db_path) as db:
                from .group import get_group_chat_messages

                return await get_group_chat_messages(
                    db, group_id, limit, offset, before_timestamp
                )
        except Exception as e:
            logger.error(
                f"Error getting group chat messages for group {group_id}: {str(e)}"
            )
            return []


class RedisCachedStorageService(IStorage):
    """Redis-cached implementation of IStorage."""

    def __init__(self, underlying_storage: IStorage, redis_url: str):
        """
        Initialize the storage service with underlying storage and Redis.

        Args:
            underlying_storage: The base storage implementation to use
            redis_url: URL for connecting to Redis
        """
        self.underlying_storage = underlying_storage
        self.redis_url = redis_url
        self.redis = None  # Will be initialized later

    async def initialize(self) -> None:
        """Initialize the storage backend."""
        await self.underlying_storage.initialize()
        try:
            # Initialize Redis client
            self.redis = redis.Redis.from_url(self.redis_url, decode_responses=False)
            # Test connection
            await self.redis.ping()
            logger.info(f"Redis connected successfully at {self.redis_url}")
        except Exception as e:
            logger.warning(
                f"Failed to initialize Redis: {str(e)}. Falling back to direct database access."
            )
            self.redis = None

    async def close(self) -> None:
        """Clean up resources."""
        await self.underlying_storage.close()
        if self.redis:
            await self.redis.close()

    # === Helper methods for Redis operations ===

    async def _cache_set(self, key: str, value: Any, ttl: int) -> bool:
        """
        Set a value in the Redis cache with TTL.

        Args:
            key: Redis key
            value: Value to cache (will be serialized if needed)
            ttl: Time-to-live in seconds

        Returns:
            True if successful, False on error
        """
        if not self.redis:
            return False

        try:
            # Handle different types of values
            if isinstance(value, BaseModel):
                data = value.model_dump_json().encode("utf-8")
            elif value is None:
                data = NOT_FOUND_MARKER.encode("utf-8")
            elif isinstance(value, (list, dict)):
                data = json.dumps(value).encode("utf-8")
            else:
                data = str(value).encode("utf-8")

            await self.redis.set(key, data, ex=ttl)
            return True
        except Exception as e:
            logger.error(f"Redis error in _cache_set for key {key}: {str(e)}")
            return False

    async def _cache_get(
        self, key: str, model_type: Optional[Type[BaseModel]] = None
    ) -> Any:
        """
        Get a value from the Redis cache.

        Args:
            key: Redis key
            model_type: Optional Pydantic model type for deserialization

        Returns:
            Deserialized value, or None if not found or on error
        """
        if not self.redis:
            return None

        try:
            data = await self.redis.get(key)
            if not data:
                return None

            # Handle negatively cached values
            if data.decode("utf-8") == NOT_FOUND_MARKER:
                return None

            # Deserialize according to expected type
            if model_type:
                return model_type.model_validate_json(data)

            # Try to decode as JSON, fall back to string
            try:
                return json.loads(data.decode("utf-8"))
            except Exception:
                return data.decode("utf-8")

        except Exception as e:
            logger.error(f"Redis error in _cache_get for key {key}: {str(e)}")
            return None

    async def _cache_delete(self, *keys) -> bool:
        """
        Delete one or more keys from the Redis cache.

        Args:
            *keys: Variable number of keys to delete

        Returns:
            True if successful, False on error
        """
        if not self.redis or not keys:
            return False

        try:
            await self.redis.delete(*keys)
            return True
        except Exception as e:
            logger.error(f"Redis error in _cache_delete for keys {keys}: {str(e)}")
            return False

    async def _cache_mget(
        self, keys: List[str], model_type: Optional[Type[BaseModel]] = None
    ) -> Dict[str, Any]:
        """
        Get multiple values from the Redis cache.

        Args:
            keys: List of Redis keys
            model_type: Optional Pydantic model type for deserialization

        Returns:
            Dictionary mapping keys to their values (None for keys not found)
        """
        if not self.redis or not keys:
            return {}

        try:
            result = {}
            values = await self.redis.mget(keys)

            for i, key in enumerate(keys):
                value = values[i]
                if not value:
                    result[key] = None
                    continue

                # Handle negatively cached values
                if value.decode("utf-8") == NOT_FOUND_MARKER:
                    result[key] = None
                    continue

                # Deserialize according to expected type
                if model_type:
                    result[key] = model_type.model_validate_json(value)
                else:
                    try:
                        result[key] = json.loads(value.decode("utf-8"))
                    except Exception:
                        result[key] = value.decode("utf-8")

            return result
        except Exception as e:
            logger.error(f"Redis error in _cache_mget for keys {keys}: {str(e)}")
            return {}

    async def _cache_zadd(self, key: str, mapping: Dict[Any, float], ttl: int) -> bool:
        """
        Add one or more members to a sorted set, creating if not existing.

        Args:
            key: Redis key
            mapping: Dict mapping members to scores
            ttl: Time-to-live in seconds

        Returns:
            True if successful, False on error
        """
        if not self.redis or not mapping:
            return False

        try:
            await self.redis.zadd(key, mapping)
            await self.redis.expire(key, ttl)
            return True
        except Exception as e:
            logger.error(f"Redis error in _cache_zadd for key {key}: {str(e)}")
            return False

    async def _cache_zrange(
        self,
        key: str,
        start: int,
        end: int,
        desc: bool = False,
        withscores: bool = False,
    ) -> List[Any]:
        """
        Get a range of members from a sorted set.

        Args:
            key: Redis key
            start: Start index
            end: End index
            desc: Whether to sort in descending order
            withscores: Whether to include scores in the result

        Returns:
            List of members (or member-score pairs if withscores=True)
        """
        if not self.redis:
            return []

        try:
            if desc:
                return await self.redis.zrevrange(
                    key, start, end, withscores=withscores
                )
            else:
                return await self.redis.zrange(key, start, end, withscores=withscores)
        except Exception as e:
            logger.error(f"Redis error in _cache_zrange for key {key}: {str(e)}")
            return []

    async def _cache_zrangebyscore(
        self,
        key: str,
        min_score: float,
        max_score: float,
        start: int = 0,
        num: int = -1,
        desc: bool = False,
        withscores: bool = False,
    ) -> List[Any]:
        """
        Get members from a sorted set with scores within a range.

        Args:
            key: Redis key
            min_score: Minimum score
            max_score: Maximum score
            start: Start offset
            num: Number of items to return (-1 for all)
            desc: Whether to sort in descending order
            withscores: Whether to include scores in the result

        Returns:
            List of members (or member-score pairs if withscores=True)
        """
        if not self.redis:
            return []

        try:
            if desc:
                return await self.redis.zrevrangebyscore(
                    key,
                    max_score,
                    min_score,
                    start=start,
                    num=num,
                    withscores=withscores,
                )
            else:
                return await self.redis.zrangebyscore(
                    key,
                    min_score,
                    max_score,
                    start=start,
                    num=num,
                    withscores=withscores,
                )
        except Exception as e:
            logger.error(f"Redis error in _cache_zrangebyscore for key {key}: {str(e)}")
            return []

    # === Implement all required methods from IStorage ===
    # For each method, we'll first check the cache, and if not found,
    # call the underlying storage and update the cache

    # --- User Operations ---
    async def create_user(
        self,
        username: str,
        password: str,
        b64_identity_public_key: Optional[str] = None,
    ) -> Optional[User]:
        """Create a new user with caching."""
        # DB operation first
        user = await self.underlying_storage.create_user(
            username, password, b64_identity_public_key
        )

        # Cache the result if successful
        if user:
            # Cache by both ID and username
            await self._cache_set(f"user:id:{user.user_id}", user, TTL_USER_OBJECT)
            await self._cache_set(
                f"user:username:{user.username}", user, TTL_USER_OBJECT
            )
            logger.info(f"Cached new user: {username} (ID: {user.user_id})")

        return user

    async def get_user_by_username(self, username: str) -> Optional[User]:
        """Retrieve a user by their username with caching."""
        # Try cache first
        cache_key = f"user:username:{username}"
        user = await self._cache_get(cache_key, User)

        # If not in cache, try DB
        if not user:
            user = await self.underlying_storage.get_user_by_username(username)
            if user:
                # Cache positive result
                await self._cache_set(cache_key, user, TTL_USER_OBJECT)
                await self._cache_set(f"user:id:{user.user_id}", user, TTL_USER_OBJECT)
            else:
                # Cache negative result
                await self._cache_set(cache_key, None, TTL_USER_OBJECT)

        return user

    async def get_user_by_user_id(self, user_id: UserId) -> Optional[User]:
        """Retrieve a user by their user_id with caching."""
        # Try cache first
        cache_key = f"user:id:{user_id}"
        user = await self._cache_get(cache_key, User)

        # If not in cache, try DB
        if not user:
            user = await self.underlying_storage.get_user_by_user_id(user_id)
            if user:
                # Cache positive result
                await self._cache_set(cache_key, user, TTL_USER_OBJECT)
                await self._cache_set(
                    f"user:username:{user.username}", user, TTL_USER_OBJECT
                )
            else:
                # Cache negative result
                await self._cache_set(cache_key, None, TTL_USER_OBJECT)

        return user

    async def get_all_users(self) -> List[User]:
        """Retrieve all registered users - this is not cached as it's a dynamic list."""
        return await self.underlying_storage.get_all_users()

    async def verify_user_credentials(
        self, username: str, password: str
    ) -> Optional[User]:
        """Verify user credentials - not cached for security reasons."""
        return await self.underlying_storage.verify_user_credentials(username, password)

    async def update_user_last_login(self, user_id: UserId) -> bool:
        """Update the last_login_at timestamp for a user and update cache."""
        result = await self.underlying_storage.update_user_last_login(user_id)
        if result:
            # Invalidate user cache - we'd need to fetch fresh data
            await self._cache_delete(f"user:id:{user_id}")
            # Could also get the user and update the cache, but simpler to invalidate
        return result

    async def update_user_identity_public_key(
        self, user_id: UserId, b64_identity_public_key: str
    ) -> bool:
        """Update the identity public key for a user and update cache."""
        result = await self.underlying_storage.update_user_identity_public_key(
            user_id, b64_identity_public_key
        )
        if result:
            # Invalidate user cache - we'd need to fetch fresh data
            await self._cache_delete(f"user:id:{user_id}")
        return result

    async def get_users_by_ids(self, user_ids: List[UserId]) -> List[User]:
        """Retrieve multiple users by their user_ids with caching."""
        result = []
        cache_keys = [f"user:id:{user_id}" for user_id in user_ids]

        # Try cache first
        cached_data = await self._cache_mget(cache_keys, User)

        # Collect user_ids not found in cache
        missing_user_ids = []
        for i, user_id in enumerate(user_ids):
            cache_key = cache_keys[i]
            user = cached_data.get(cache_key)
            if user:
                result.append(user)
            else:
                missing_user_ids.append(user_id)

        # Fetch missing users from DB
        if missing_user_ids:
            db_users = await self.underlying_storage.get_users_by_ids(missing_user_ids)
            result.extend(db_users)

            # Cache the newly fetched users
            for user in db_users:
                await self._cache_set(f"user:id:{user.user_id}", user, TTL_USER_OBJECT)
                await self._cache_set(
                    f"user:username:{user.username}", user, TTL_USER_OBJECT
                )

        return result

    # --- Session Operations ---
    async def create_user_session(
        self, user_id: UserId, token: Optional[SessionToken] = None
    ) -> Optional[UserSession]:
        """Create a new session for a user with caching."""
        session = await self.underlying_storage.create_user_session(user_id, token)
        if session and session.token:
            await self._cache_set(
                f"session:token:{session.token}", session, TTL_SESSION_OBJECT
            )
        return session

    async def get_session_by_token(self, token: SessionToken) -> Optional[UserSession]:
        """Retrieve a session by its token with caching."""
        cache_key = f"session:token:{token}"
        session = await self._cache_get(cache_key, UserSession)

        if not session:
            session = await self.underlying_storage.get_session_by_token(token)
            if session:
                await self._cache_set(cache_key, session, TTL_SESSION_OBJECT)
            else:
                await self._cache_set(cache_key, None, TTL_SESSION_OBJECT)

        return session

    async def delete_session(self, token: SessionToken) -> bool:
        """Delete a session by its token and remove from cache."""
        result = await self.underlying_storage.delete_session(token)
        if result:
            await self._cache_delete(f"session:token:{token}")
        return result

    # --- Signed Pre-Key Operations ---
    async def create_signed_pre_key(
        self,
        user_id: UserId,
        key_id: SignedPreKeyId,
        b64_public_key: str,
        signature: str,
    ) -> Optional[StoredSignedPreKey]:
        """Create a new signed pre-key for a user with caching."""
        key = await self.underlying_storage.create_signed_pre_key(
            user_id, key_id, b64_public_key, signature
        )
        if key:
            # Cache by both user_id and key_id
            await self._cache_set(
                f"signed_prekey:user:{user_id}", key, TTL_PREKEY_OBJECT
            )
            await self._cache_set(
                f"signed_prekey:user:{user_id}:key:{key_id}", key, TTL_PREKEY_OBJECT
            )
        return key

    async def get_signed_pre_key_by_user_id(
        self, user_id: UserId
    ) -> Optional[StoredSignedPreKey]:
        """Retrieve the most recent signed pre-key for a user with caching."""
        cache_key = f"signed_prekey:user:{user_id}"
        key = await self._cache_get(cache_key, StoredSignedPreKey)

        if not key:
            key = await self.underlying_storage.get_signed_pre_key_by_user_id(user_id)
            if key:
                await self._cache_set(cache_key, key, TTL_PREKEY_OBJECT)
                await self._cache_set(
                    f"signed_prekey:user:{user_id}:key:{key.key_id}",
                    key,
                    TTL_PREKEY_OBJECT,
                )
            else:
                await self._cache_set(cache_key, None, TTL_PREKEY_OBJECT)

        return key

    async def get_signed_pre_key_by_key_id(
        self, user_id: UserId, key_id: SignedPreKeyId
    ) -> Optional[StoredSignedPreKey]:
        """Retrieve a specific signed pre-key by user_id and key_id with caching."""
        cache_key = f"signed_prekey:user:{user_id}:key:{key_id}"
        key = await self._cache_get(cache_key, StoredSignedPreKey)

        if not key:
            key = await self.underlying_storage.get_signed_pre_key_by_key_id(
                user_id, key_id
            )
            if key:
                await self._cache_set(cache_key, key, TTL_PREKEY_OBJECT)
            else:
                await self._cache_set(cache_key, None, TTL_PREKEY_OBJECT)

        return key

    async def delete_signed_pre_key(
        self, user_id: UserId, key_id: SignedPreKeyId
    ) -> bool:
        """Delete a signed pre-key and remove from cache."""
        result = await self.underlying_storage.delete_signed_pre_key(user_id, key_id)
        if result:
            # Invalidate both caches
            await self._cache_delete(
                f"signed_prekey:user:{user_id}",
                f"signed_prekey:user:{user_id}:key:{key_id}",
            )
        return result

    # --- One-Time Pre-Key Operations ---
    # For brevity, only implementing a few methods as examples
    # The rest would follow the same pattern

    async def create_one_time_pre_key(
        self,
        user_id: UserId,
        key_id: OneTimePreKeyId,
        b64_public_key: str,
    ) -> Optional[StoredOneTimePreKey]:
        """Create a new one-time pre-key for a user."""
        # This is a write operation, so go directly to storage
        key = await self.underlying_storage.create_one_time_pre_key(
            user_id, key_id, b64_public_key
        )
        # No need to cache individual OTP keys as they're used once
        # We will invalidate the count cache though
        if key:
            await self._cache_delete(f"otp_count:user:{user_id}")
        return key

    async def create_one_time_pre_keys_batch(
        self,
        user_id: UserId,
        keys: List[tuple[OneTimePreKeyId, str]],
    ) -> List[StoredOneTimePreKey]:
        """Create multiple one-time pre-keys in a single transaction."""
        created_keys = await self.underlying_storage.create_one_time_pre_keys_batch(
            user_id, keys
        )
        # Invalidate the count cache
        if created_keys:
            await self._cache_delete(f"otp_count:user:{user_id}")
        return created_keys

    async def get_active_one_time_pre_key(
        self, user_id: UserId
    ) -> Optional[StoredOneTimePreKey]:
        """Retrieve and mark as used an active one-time pre-key for a user."""
        # This modifies state, so go directly to storage
        key = await self.underlying_storage.get_active_one_time_pre_key(user_id)
        # Invalidate the count cache if a key was retrieved
        if key:
            await self._cache_delete(f"otp_count:user:{user_id}")
        return key

    async def count_active_one_time_pre_keys(self, user_id: UserId) -> int:
        """Count the number of active one-time pre-keys for a user with caching."""
        cache_key = f"otp_count:user:{user_id}"
        count = await self._cache_get(cache_key)

        if count is None:
            count = await self.underlying_storage.count_active_one_time_pre_keys(
                user_id
            )
            await self._cache_set(cache_key, count, TTL_PREKEY_OBJECT)

        return count

    # The remaining methods would be implemented following the same pattern:
    # 1. Check cache first for read operations
    # 2. Fall back to underlying storage if not in cache
    # 3. Update cache with results
    # 4. For write operations, call underlying storage first then update/invalidate cache

    # For brevity, we'll delegate the rest to the underlying storage
    # In a real implementation, each method would be properly cached

    # --- One-Time Pre-Key Operations (remaining) ---
    async def get_one_time_pre_keys_by_user_id(
        self, user_id: UserId, status: Optional[OTPKeyStatus] = None
    ) -> List[StoredOneTimePreKey]:
        return await self.underlying_storage.get_one_time_pre_keys_by_user_id(
            user_id, status
        )

    async def delete_used_one_time_pre_keys(self, user_id: UserId) -> int:
        result = await self.underlying_storage.delete_used_one_time_pre_keys(user_id)
        if result > 0:
            await self._cache_delete(f"otp_count:user:{user_id}")
        return result

    # --- Private Chat Operations ---
    async def create_private_chat_message(
        self,
        sender_user_id: UserId,
        recipient_user_id: UserId,
        content: MessageContent,
        message_id: Optional[str] = None,
    ) -> Optional[PrivateChatMessage]:
        return await self.underlying_storage.create_private_chat_message(
            sender_user_id, recipient_user_id, content, message_id
        )

    async def get_private_chat_message_by_id(
        self, message_id: str
    ) -> Optional[PrivateChatMessage]:
        return await self.underlying_storage.get_private_chat_message_by_id(message_id)

    async def recall_private_chat_message(
        self, message_id: str, user_id: UserId
    ) -> bool:
        return await self.underlying_storage.recall_private_chat_message(
            message_id, user_id
        )

    async def get_private_chat_messages_between_users(
        self,
        user_id1: UserId,
        user_id2: UserId,
        limit: Optional[int] = None,
        offset: Optional[int] = None,
        before_timestamp: Optional[datetime] = None,
    ) -> List[PrivateChatMessage]:
        return await self.underlying_storage.get_private_chat_messages_between_users(
            user_id1, user_id2, limit, offset, before_timestamp
        )

    async def get_private_chat_messages_for_user(
        self,
        user_id: UserId,
        limit: Optional[int] = None,
        offset: Optional[int] = None,
        before_timestamp: Optional[datetime] = None,
    ) -> List[PrivateChatMessage]:
        return await self.underlying_storage.get_private_chat_messages_for_user(
            user_id, limit, offset, before_timestamp
        )

    async def delete_private_chat_message(self, message_id: str) -> bool:
        return await self.underlying_storage.delete_private_chat_message(message_id)

    async def count_private_chat_messages_between_users(
        self, user_id1: UserId, user_id2: UserId
    ) -> int:
        return await self.underlying_storage.count_private_chat_messages_between_users(
            user_id1, user_id2
        )

    async def get_recent_conversations_for_user(
        self, user_id: UserId, limit: Optional[int] = None
    ) -> List[dict]:
        return await self.underlying_storage.get_recent_conversations_for_user(
            user_id, limit
        )

    # --- Group Operations ---
    async def create_group(
        self,
        group_name: str,
        creator_user_id: UserId,
        group_description: Optional[str] = None,
    ) -> Optional[Group]:
        return await self.underlying_storage.create_group(
            group_name, creator_user_id, group_description
        )

    async def get_group_by_id(self, group_id: GroupId) -> Optional[Group]:
        return await self.underlying_storage.get_group_by_id(group_id)

    async def update_group_info(
        self,
        group_id: GroupId,
        group_name: Optional[str] = None,
        group_description: Optional[str] = None,
    ) -> bool:
        return await self.underlying_storage.update_group_info(
            group_id, group_name, group_description
        )

    async def get_groups_for_user(self, user_id: UserId) -> List[dict]:
        return await self.underlying_storage.get_groups_for_user(user_id)

    async def get_all_groups(self) -> List[dict]:
        return await self.underlying_storage.get_all_groups()

    # --- Group Member Operations ---
    async def add_group_member(
        self, group_id: GroupId, user_id: UserId, role: Optional[GroupUserRole] = None
    ) -> Optional[GroupMember]:
        return await self.underlying_storage.add_group_member(group_id, user_id, role)

    async def remove_group_member(self, group_id: GroupId, user_id: UserId) -> bool:
        return await self.underlying_storage.remove_group_member(group_id, user_id)

    async def is_user_in_group(self, group_id: GroupId, user_id: UserId) -> bool:
        return await self.underlying_storage.is_user_in_group(group_id, user_id)

    async def get_group_members(self, group_id: GroupId) -> List[GroupMember]:
        return await self.underlying_storage.get_group_members(group_id)

    # --- Group Chat Message Operations ---
    async def create_group_chat_message(
        self,
        group_id: GroupId,
        sender_user_id: UserId,
        content: str,
        message_id: Optional[str] = None,
    ) -> Optional[GroupChatMessage]:
        return await self.underlying_storage.create_group_chat_message(
            group_id, sender_user_id, content, message_id
        )

    async def get_group_chat_message_by_id(
        self, message_id: str
    ) -> Optional[GroupChatMessage]:
        return await self.underlying_storage.get_group_chat_message_by_id(message_id)

    async def recall_group_chat_message(self, message_id: str, user_id: UserId) -> bool:
        return await self.underlying_storage.recall_group_chat_message(
            message_id, user_id
        )

    async def get_group_chat_messages(
        self,
        group_id: GroupId,
        limit: Optional[int] = None,
        offset: Optional[int] = None,
        before_timestamp: Optional[datetime] = None,
    ) -> List[GroupChatMessage]:
        return await self.underlying_storage.get_group_chat_messages(
            group_id, limit, offset, before_timestamp
        )
