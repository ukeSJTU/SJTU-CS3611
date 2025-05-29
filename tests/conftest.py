import sqlite3
from datetime import datetime
from pathlib import Path
from typing import AsyncGenerator

import aiosqlite
import pytest

from src.server.database.db_init import initialize_database


def adapt_datetime_iso(date_time: datetime) -> str:
    """Convert a Python datetime.datetime into a timezone-naive ISO 8601 date string."""
    return date_time.isoformat()


def convert_timestamp(time_stamp: bytes) -> datetime:
    """Convert an ISO 8601 formatted bytestring to a datetime.datetime object."""
    return datetime.strptime(time_stamp.decode("utf-8"), "%Y-%m-%dT%H:%M:%S.%f")


# Register adapters for datetime objects in SQLite
@pytest.fixture(scope="session", autouse=True)
def setup_sqlite_adapters():
    sqlite3.register_adapter(datetime, adapt_datetime_iso)
    sqlite3.register_converter("timestamp", convert_timestamp)


@pytest.fixture
async def db_connection(tmp_path: Path) -> AsyncGenerator[aiosqlite.Connection, None]:
    """
    Provide a temporary test database connection.

    Args:
        tmp_path: Pytest temporary path fixture

    Yields:
        SQLite connection to a test database
    """
    test_db_file = tmp_path / "test_app.db"
    db_path_str = str(test_db_file)

    # Initialize test database (creates tables)
    await initialize_database(db_path_str)

    db = await aiosqlite.connect(db_path_str)
    await db.execute("PRAGMA foreign_keys = ON")

    yield db

    await db.close()
