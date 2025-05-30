from abc import ABC, abstractmethod
from typing import List, Optional

import aiosqlite

from src.common.logger import logger
from src.common.models import SessionToken, User, UserId, UserSession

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
    async def create_user(self, username: str, password: str) -> Optional[User]:
        """
        Create a new user with the given username and password.

        Args:
            username: The unique username for the user
            password: The plaintext password to be hashed and stored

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
    async def get_users_by_ids(self, user_ids: List[UserId]) -> List[User]:
        """
        Retrieve multiple users by their user_ids.

        Args:
            user_ids: List of user_ids to retrieve

        Returns:
            List of User models for the found users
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
    async def create_user(self, username: str, password: str) -> Optional[User]:
        """Create a new user with the given username and password."""
        try:
            async with aiosqlite.connect(self.db_path) as db:
                return await db_user.create_user(db, username, password)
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
