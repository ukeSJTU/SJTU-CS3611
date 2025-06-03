from abc import ABC, abstractmethod
from datetime import datetime
from typing import List, Optional

import aiosqlite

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
