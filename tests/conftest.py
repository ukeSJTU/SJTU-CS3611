import sqlite3
from datetime import datetime

import pytest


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
