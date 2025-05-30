import sqlite3
from datetime import datetime
from pathlib import Path
from typing import TYPE_CHECKING, AsyncGenerator, Dict
from unittest.mock import Mock

import aiosqlite
import pytest

from src.client.state import ApplicationState
from src.common.config import ClientConfig, LogConfig, TLSClientConfig
from src.server.database.db_init import initialize_database
from src.utils.protocol import (
    LoginResponseMessage,
    LoginResponsePayload,
    LogoutResponseMessage,
    LogoutResponsePayload,
    MessageType,
    RegisterResponseMessage,
    RegisterResponsePayload,
)
from src.utils.protocol.unions import AnyMessage

if TYPE_CHECKING:
    from pytest_mock.plugin import MockerFixture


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


@pytest.fixture
def client_config() -> ClientConfig:
    """
    Sample client configuration for testing.

    Returns:
        ClientConfig: A configured client configuration object.
    """
    return ClientConfig(
        server_host="localhost",
        server_port=8443,
        log=LogConfig(
            level="INFO",
            file_path="test.log",
            format="{time} | {level} | {message}",
            rotation="1 MB",
            retention="7 days",
        ),
        tls=TLSClientConfig(enabled=False),
    )


@pytest.fixture
def app_state() -> ApplicationState:
    """
    Fresh application state instance.

    Returns:
        ApplicationState: A new ApplicationState instance.
    """
    return ApplicationState()


@pytest.fixture
def mock_connection_manager(mocker: "MockerFixture") -> Mock:
    """
    Mock ConnectionManager with common methods.

    Args:
        mocker: pytest-mock's MockerFixture.

    Returns:
        Mock: A mocked ConnectionManager instance.
    """
    mock_manager = mocker.Mock()
    mock_manager.is_connected = True
    mock_manager.connect.return_value = True
    mock_manager.disconnect.return_value = None
    mock_manager.send_message.return_value = True
    return mock_manager


@pytest.fixture
def sample_auth_messages() -> Dict[str, AnyMessage]:
    """
    Sample authentication protocol messages.

    Returns:
        Dict[str, AnyMessage]: Dictionary of sample auth messages.
    """
    return {
        "register_success": RegisterResponseMessage(
            type=MessageType.REGISTER_RESPONSE,
            payload=RegisterResponsePayload(
                success=True, message="Registration successful"
            ),
        ),
        "register_failure": RegisterResponseMessage(
            type=MessageType.REGISTER_RESPONSE,
            payload=RegisterResponsePayload(
                success=False, message="Username already exists"
            ),
        ),
        "login_success": LoginResponseMessage(
            type=MessageType.LOGIN_RESPONSE,
            payload=LoginResponsePayload(
                success=True,
                message="Login successful",
                user_id="test_user_123",
                username="testuser",
                low_opk_count_warning=False,
            ),
        ),
        "login_failure": LoginResponseMessage(
            type=MessageType.LOGIN_RESPONSE,
            payload=LoginResponsePayload(
                success=False,
                message="Invalid credentials",
                user_id=None,
                username=None,
                low_opk_count_warning=False,
            ),
        ),
        "logout_success": LogoutResponseMessage(
            type=MessageType.LOGOUT_RESPONSE,
            payload=LogoutResponsePayload(success=True, message="Logout successful"),
        ),
    }


@pytest.fixture
def mock_network_manager(mocker: "MockerFixture") -> Mock:
    """
    Mock NetworkManager with common methods.

    Args:
        mocker: pytest-mock's MockerFixture.

    Returns:
        Mock: A mocked NetworkManager instance.
    """
    mock_manager = mocker.Mock()
    mock_manager.connect.return_value = True
    mock_manager.disconnect.return_value = None
    mock_manager.send_data.return_value = True
    mock_manager.is_connected = True
    return mock_manager
