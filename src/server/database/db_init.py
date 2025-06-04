import asyncio
import os

import aiosqlite

from src.common.logger import logger


async def _create_user_table(db: aiosqlite.Connection) -> None:
    # Create users table
    await db.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id TEXT UNIQUE NOT NULL,
            username TEXT UNIQUE NOT NULL,
            hashed_password TEXT NOT NULL,
            b64_identity_public_key TEXT,
            created_at TIMESTAMP NOT NULL,
            last_login_at TIMESTAMP
        )
    """)


async def _create_user_sessions_table(db: aiosqlite.Connection) -> None:
    # Create user_sessions table
    await db.execute("""
        CREATE TABLE IF NOT EXISTS user_sessions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            token TEXT UNIQUE NOT NULL,
            user_id TEXT NOT NULL,
            b64_ephemeral_public_key TEXT,
            created_at TIMESTAMP NOT NULL,
            expires_at TIMESTAMP NOT NULL,
            FOREIGN KEY (user_id) REFERENCES users (user_id)
        )
    """)


async def _create_signed_pre_keys_table(db: aiosqlite.Connection) -> None:
    """Create signed_pre_keys table for storing user's signed pre-keys."""
    await db.execute("""
        CREATE TABLE IF NOT EXISTS signed_pre_keys (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id TEXT NOT NULL,
            key_id INTEGER NOT NULL,
            b64_public_key TEXT NOT NULL,
            signature TEXT NOT NULL,
            created_at TIMESTAMP NOT NULL,
            UNIQUE(user_id, key_id),
            FOREIGN KEY (user_id) REFERENCES users (user_id)
        )
    """)


async def _create_one_time_pre_keys_table(db: aiosqlite.Connection) -> None:
    """Create one_time_pre_keys table for storing user's one-time pre-keys."""
    await db.execute("""
        CREATE TABLE IF NOT EXISTS one_time_pre_keys (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id TEXT NOT NULL,
            key_id INTEGER NOT NULL,
            b64_public_key TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'ACTIVE',
            created_at TIMESTAMP NOT NULL,
            UNIQUE(user_id, key_id),
            FOREIGN KEY (user_id) REFERENCES users (user_id)
        )
    """)


async def _create_private_chat_messages_table(db: aiosqlite.Connection) -> None:
    """Create private_chat_messages table for storing private chat messages."""
    await db.execute("""
        CREATE TABLE IF NOT EXISTS private_chat_messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            message_id TEXT UNIQUE NOT NULL,
            sender_user_id TEXT NOT NULL,
            recipient_user_id TEXT NOT NULL,
            content_type TEXT NOT NULL,
            content_body TEXT NOT NULL,
            sender_identity_public_key TEXT,
            sender_ephemeral_public_key TEXT,
            recipient_signed_pre_key_id INTEGER,
            recipient_one_time_pre_key_id INTEGER,
            ratchet_header_sender_ratchet_public_key TEXT,
            ratchet_header_message_number_in_chain INTEGER,
            ratchet_header_previous_message_number_in_chain INTEGER,
            status TEXT NOT NULL DEFAULT 'ACTIVE',
            created_at TIMESTAMP NOT NULL,
            recalled_at TIMESTAMP,
            FOREIGN KEY (sender_user_id) REFERENCES users (user_id),
            FOREIGN KEY (recipient_user_id) REFERENCES users (user_id)
        )
    """)


async def _create_groups_table(db: aiosqlite.Connection) -> None:
    """Create groups table for storing chat groups."""
    await db.execute("""
        CREATE TABLE IF NOT EXISTS groups (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            group_id TEXT UNIQUE NOT NULL,
            group_name TEXT NOT NULL,
            group_description TEXT,
            creator_user_id TEXT NOT NULL,
            created_at TIMESTAMP NOT NULL,
            FOREIGN KEY (creator_user_id) REFERENCES users (user_id)
        )
    """)


async def _create_group_members_table(db: aiosqlite.Connection) -> None:
    """Create group_members table for storing group memberships."""
    await db.execute("""
        CREATE TABLE IF NOT EXISTS group_members (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            group_id TEXT NOT NULL,
            user_id TEXT NOT NULL,
            joined_at TIMESTAMP NOT NULL,
            role TEXT NOT NULL DEFAULT 'MEMBER',
            UNIQUE(group_id, user_id),
            FOREIGN KEY (group_id) REFERENCES groups (group_id),
            FOREIGN KEY (user_id) REFERENCES users (user_id)
        )
    """)


async def _create_group_chat_messages_table(db: aiosqlite.Connection) -> None:
    """Create group_chat_messages table for storing group chat messages."""
    await db.execute("""
        CREATE TABLE IF NOT EXISTS group_chat_messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            message_id TEXT UNIQUE NOT NULL,
            group_id TEXT NOT NULL,
            sender_user_id TEXT NOT NULL,
            content TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'ACTIVE',
            created_at TIMESTAMP NOT NULL,
            recalled_at TIMESTAMP,
            FOREIGN KEY (group_id) REFERENCES groups (group_id),
            FOREIGN KEY (sender_user_id) REFERENCES users (user_id)
        )
    """)


async def initialize_database(db_path: str) -> None:
    """
    Initialize the SQLite database with all required tables.

    This function creates all necessary tables for the chat system including:
    - Users table
    - User sessions table
    - Signed pre-keys table
    - One-time pre-keys table
    - Private chat messages table
    - Groups table
    - Group members table
    - Group chat messages table

    Args:
        db_path: Path to the SQLite database file

    Raises:
        Exception: If database initialization fails
    """
    # Create the directory if it doesn't exist
    db_path = os.path.abspath(db_path)
    os.makedirs(os.path.dirname(db_path), exist_ok=True)

    async with aiosqlite.connect(db_path) as db:
        # Enable foreign key constraints
        await db.execute("PRAGMA foreign_keys = ON")
        await db.executescript("PRAGMA journal_mode=WAL;")
        await db.executescript(
            "PRAGMA busy_timeout = 5000;"
        )  # Set busy timeout to 5 seconds

        logger.info("Creating users table...")
        await _create_user_table(db)

        logger.info("Creating user sessions table...")
        await _create_user_sessions_table(db)

        logger.info("Creating signed pre-keys table...")
        await _create_signed_pre_keys_table(db)

        logger.info("Creating one-time pre-keys table...")
        await _create_one_time_pre_keys_table(db)

        logger.info("Creating private chat messages table...")
        await _create_private_chat_messages_table(db)

        logger.info("Creating groups table...")
        await _create_groups_table(db)

        logger.info("Creating group members table...")
        await _create_group_members_table(db)

        logger.info("Creating group chat messages table...")
        await _create_group_chat_messages_table(db)

        await db.commit()
        logger.info(f"Database initialized at {db_path}")


# This is intended to be run when server starts, but can also be run manually
if __name__ == "__main__":
    asyncio.run(initialize_database("database.db"))
