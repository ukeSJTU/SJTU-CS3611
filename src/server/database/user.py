from datetime import UTC, datetime
from typing import List, Optional

import aiosqlite
import bcrypt

from src.common.logger import logger
from src.common.models import User, UserId


def hash_password(password: str) -> str:
    """
    Hash a password for storage.

    Args:
        password: The plaintext password to hash

    Returns:
        Hexadecimal string representation of the password hash
    """
    hashed_password = bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()
    return hashed_password


async def create_user(
    db: aiosqlite.Connection,
    username: str,
    password: str,
    b64_identity_public_key: Optional[str] = None,
) -> Optional[User]:
    """
    Create a new user in the database.

    Args:
        db: Database connection
        username: Username for the new user
        password: Password for the new user (will be hashed)
        b64_identity_public_key: Optional Base64 encoded Ed25519 identity public key

    Returns:
        User object if successful, None otherwise
    """
    try:
        # Generate a unique user_id
        user_id = User.generate_user_id()
        hashed_password = hash_password(password)
        created_at = datetime.now(UTC)

        # Insert the new user
        query = """
            INSERT INTO users (user_id, username, hashed_password, b64_identity_public_key, created_at)
            VALUES (?, ?, ?, ?, ?)
        """
        cursor = await db.execute(
            query,
            (user_id, username, hashed_password, b64_identity_public_key, created_at),
        )
        await db.commit()

        # Return the created user
        user = User(
            id=cursor.lastrowid,
            user_id=UserId(user_id),
            username=username,
            hashed_password=hashed_password,
            b64_identity_public_key=b64_identity_public_key,
            created_at=created_at,
        )
        logger.info(f"Created new user: {username} (ID: {user_id})")
        return user

    except aiosqlite.IntegrityError as e:
        logger.error(f"Failed to create user {username}: {str(e)}")
        await db.rollback()
        return None
    except Exception as e:
        logger.error(f"Unexpected error creating user {username}: {str(e)}")
        await db.rollback()
        return None


async def get_user_by_username(
    db: aiosqlite.Connection, username: str
) -> Optional[User]:
    """
    Retrieve a user by username.

    Args:
        db: Database connection
        username: The username to look up

    Returns:
        User object if found, None otherwise
    """
    try:
        query = """
            SELECT id, user_id, username, hashed_password, b64_identity_public_key, created_at, last_login_at 
            FROM users WHERE username = ?
        """
        async with db.execute(query, (username,)) as cursor:
            row = await cursor.fetchone()
            if row:
                return User(
                    id=row[0],
                    user_id=UserId(row[1]),
                    username=row[2],
                    hashed_password=row[3],
                    b64_identity_public_key=row[4],
                    created_at=row[5],
                    last_login_at=row[6],
                )
            return None
    except Exception as e:
        logger.error(f"Error retrieving user by username {username}: {str(e)}")
        return None


async def get_user_by_user_id(db: aiosqlite.Connection, user_id: str) -> Optional[User]:
    """
    Retrieve a user by user_id.

    Args:
        db: Database connection
        user_id: The user_id to look up

    Returns:
        User object if found, None otherwise
    """
    try:
        query = """
            SELECT id, user_id, username, hashed_password, b64_identity_public_key, created_at, last_login_at 
            FROM users WHERE user_id = ?
        """
        async with db.execute(query, (user_id,)) as cursor:
            row = await cursor.fetchone()
            if row:
                return User(
                    id=row[0],
                    user_id=UserId(row[1]),
                    username=row[2],
                    hashed_password=row[3],
                    b64_identity_public_key=row[4],
                    created_at=row[5],
                    last_login_at=row[6],
                )
            return None
    except Exception as e:
        logger.error(f"Error retrieving user by user_id {user_id}: {str(e)}")
        return None


async def update_user_last_login(db: aiosqlite.Connection, user_id: str) -> bool:
    """
    Update the last login timestamp for a user.

    Args:
        db: Database connection
        user_id: ID of the user to update

    Returns:
        True if successful, False otherwise
    """
    try:
        last_login_at = datetime.now(UTC)
        query = "UPDATE users SET last_login_at = ? WHERE user_id = ?"
        await db.execute(query, (last_login_at, user_id))
        await db.commit()
        logger.info(f"Updated last login for user {user_id}")
        return True
    except Exception as e:
        logger.error(f"Error updating last login for user {user_id}: {str(e)}")
        await db.rollback()
        return False


async def update_user_identity_public_key(
    db: aiosqlite.Connection, user_id: str, b64_identity_public_key: str
) -> bool:
    """
    Update the identity public key for a user.

    Args:
        db: Database connection
        user_id: ID of the user to update
        b64_identity_public_key: Base64 encoded Ed25519 identity public key

    Returns:
        True if successful, False otherwise
    """
    try:
        query = "UPDATE users SET b64_identity_public_key = ? WHERE user_id = ?"
        await db.execute(query, (b64_identity_public_key, user_id))
        await db.commit()
        logger.info(f"Updated identity public key for user {user_id}")
        return True
    except Exception as e:
        logger.error(f"Error updating identity public key for user {user_id}: {str(e)}")
        await db.rollback()
        return False


async def verify_password(
    db: aiosqlite.Connection, username: str, password: str
) -> Optional[User]:
    """
    Verify a username and password combination.

    Args:
        db: Database connection
        username: Username to verify
        password: Password to check against stored hash

    Returns:
        User object if credentials are valid, None otherwise
    """
    user = await get_user_by_username(db, username)
    if user and bcrypt.checkpw(password.encode(), user.hashed_password.encode()):
        return user
    return None


async def get_users_by_ids(db: aiosqlite.Connection, user_ids: List[str]) -> List[User]:
    """
    Retrieve multiple users by their user_ids.

    Args:
        db: Database connection
        user_ids: List of user_ids to retrieve

    Returns:
        List of User objects for the found users
    """
    if not user_ids:
        return []

    try:
        # Create placeholders for the IN clause
        placeholders = ",".join(["?"] * len(user_ids))
        query = f"""
            SELECT id, user_id, username, hashed_password, b64_identity_public_key, created_at, last_login_at 
            FROM users 
            WHERE user_id IN ({placeholders})
        """

        async with db.execute(query, user_ids) as cursor:
            rows = await cursor.fetchall()
            users = []
            for row in rows:
                users.append(
                    User(
                        id=row[0],
                        user_id=UserId(row[1]),
                        username=row[2],
                        hashed_password=row[3],
                        b64_identity_public_key=row[4],
                        created_at=row[5],
                        last_login_at=row[6],
                    )
                )
            return users
    except Exception as e:
        logger.error(f"Error retrieving multiple users: {str(e)}")
        return []


async def get_all_users(db: aiosqlite.Connection) -> List[User]:
    """
    Retrieve all users from the database.

    Args:
        db: Database connection

    Returns:
        List of User objects for all registered users
    """
    try:
        query = """
            SELECT id, user_id, username, hashed_password, b64_identity_public_key, created_at, last_login_at 
            FROM users
        """

        async with db.execute(query) as cursor:
            rows = await cursor.fetchall()
            users = []
            for row in rows:
                users.append(
                    User(
                        id=row[0],
                        user_id=UserId(row[1]),
                        username=row[2],
                        hashed_password=row[3],
                        b64_identity_public_key=row[4],
                        created_at=row[5],
                        last_login_at=row[6],
                    )
                )
            return users
    except Exception as e:
        logger.error(f"Error retrieving all users: {str(e)}")
        return []
