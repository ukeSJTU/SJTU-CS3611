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
            created_at TIMESTAMP NOT NULL,
            expires_at TIMESTAMP NOT NULL,
            FOREIGN KEY (user_id) REFERENCES users (user_id)
        )
    """)


async def initialize_database(db_path: str) -> None:
    """
    Initialize the SQLite database with all required tables.

    This function creates all necessary tables for the chat system including:
    - Users table
    - User sessions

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

        logger.info("Creating users table...")
        await _create_user_table(db)

        logger.info("Creating user sessions table...")
        await _create_user_sessions_table(db)

        await db.commit()
        logger.info(f"Database initialized at {db_path}")


# This is intended to be run when server starts, but can also be run manually
if __name__ == "__main__":
    asyncio.run(initialize_database("database.db"))
