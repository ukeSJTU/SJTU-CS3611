from typing import TYPE_CHECKING, Any
from unittest.mock import mock_open

import pytest

from src.common.config import (
    ClientConfig,
    ServerConfig,
    _deep_update,
    load_client_config,
    load_server_config,
)

if TYPE_CHECKING:
    from _pytest.monkeypatch import MonkeyPatch


@pytest.mark.unit
def test_deep_update_basic() -> None:
    """Test basic dictionary update functionality."""
    source = {"a": 1, "b": 2}
    overrides = {"b": 3, "c": 4}

    result = _deep_update(source, overrides)

    assert result == {"a": 1, "b": 3, "c": 4}
    # Ensure source was modified in place
    assert source == {"a": 1, "b": 3, "c": 4}


@pytest.mark.unit
def test_deep_update_nested() -> None:
    """Test deep update with nested dictionaries."""
    source = {"a": 1, "nested": {"x": 1, "y": 2}}
    overrides = {"nested": {"y": 3, "z": 4}}

    result = _deep_update(source, overrides)

    assert result == {"a": 1, "nested": {"x": 1, "y": 3, "z": 4}}


@pytest.mark.unit
def test_deep_update_non_dict_values() -> None:
    """Test deep update where override has non-dict values for dict keys."""
    source = {"a": {"nested": {"value": 1}}}
    overrides = {"a": "simple_value"}

    result = _deep_update(source, overrides)

    assert result == {"a": "simple_value"}


@pytest.fixture
def mock_valid_client_config() -> bytes:
    """Fixture providing a valid client config TOML content."""
    return """
    server_host = "localhost"
    server_port = 8000
    default_username = "test_user"
    
    [log]
    level = "INFO"
    format = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    rotation = "10 MB"
    retention = "1 month"
    file_path = "logs/client.log"
    
    [tls]
    enabled = true
    ca_file = "certs/ca.pem"
    verify_cert = true
    server_hostname = "example.com"
    """.encode("utf-8")


@pytest.fixture
def mock_valid_server_config() -> bytes:
    """Fixture providing a valid server config TOML content."""
    return """
    server_host = "0.0.0.0"
    server_port = 8000
    
    [log]
    level = "INFO"
    format = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    rotation = "10 MB"
    retention = "1 month"
    file_path = "logs/server.log"
    
    [heartbeat]
    timeout_seconds = 30.0
    check_interval_seconds = 5.0
    
    [storage]
    sqlite_db_path = "data/chat.db"
    redis_url = "redis://localhost:6379/0"
    
    [tls]
    enabled = true
    cert_file = "certs/server.pem"
    key_file = "certs/server.key"
    """.encode("utf-8")


@pytest.mark.unit
def test_load_client_config(
    monkeypatch: "MonkeyPatch", mock_valid_client_config: bytes
) -> None:
    """
    Test loading client configuration from a mock file.

    Args:
        monkeypatch: Pytest fixture for patching functions/attributes
        mock_valid_client_config: Fixture providing test TOML content
    """
    # Mock the open function to return our test config
    monkeypatch.setattr("builtins.open", mock_open(read_data=mock_valid_client_config))

    # Mock os.path.exists to return True for any path
    monkeypatch.setattr("os.path.exists", lambda _: True)

    config = load_client_config()

    assert isinstance(config, ClientConfig)
    assert config.server_host == "localhost"
    assert config.server_port == 8000
    assert config.default_username == "test_user"
    assert config.log.level == "INFO"
    assert config.tls.enabled is True
    assert config.tls.ca_file == "certs/ca.pem"


@pytest.mark.unit
def test_load_client_config_with_overrides(
    monkeypatch: "MonkeyPatch", mock_valid_client_config: bytes
) -> None:
    """
    Test loading client configuration with provided overrides.

    Args:
        monkeypatch: Pytest fixture for patching functions/attributes
        mock_valid_client_config: Fixture providing test TOML content
    """
    # Mock the open function to return our test config
    monkeypatch.setattr("builtins.open", mock_open(read_data=mock_valid_client_config))

    # Override some config values
    overrides = {
        "server_host": "other-host",
        "log": {"level": "DEBUG"},
        "tls": {"enabled": False},
    }

    config = load_client_config(config_overrides=overrides)

    assert config.server_host == "other-host"
    assert config.log.level == "DEBUG"
    assert config.tls.enabled is False
    # These should remain unchanged
    assert config.server_port == 8000


@pytest.mark.unit
def test_load_client_config_file_not_found(monkeypatch: "MonkeyPatch") -> None:
    """
    Test that FileNotFoundError is raised when the config file doesn't exist.

    Args:
        monkeypatch: Pytest fixture for patching functions/attributes
    """

    # Mock open to raise FileNotFoundError
    def mock_open_raises(*args: Any, **kwargs: Any) -> None:
        raise FileNotFoundError(f"Mock file not found: {args[0]}")

    monkeypatch.setattr("builtins.open", mock_open_raises)

    with pytest.raises(FileNotFoundError):
        load_client_config()


@pytest.mark.unit
def test_load_server_config(
    monkeypatch: "MonkeyPatch", mock_valid_server_config: bytes
) -> None:
    """
    Test loading server configuration from a mock file.

    Args:
        monkeypatch: Pytest fixture for patching functions/attributes
        mock_valid_server_config: Fixture providing test TOML content
    """
    # Mock the open function to return our test config
    monkeypatch.setattr("builtins.open", mock_open(read_data=mock_valid_server_config))

    config = load_server_config()

    assert isinstance(config, ServerConfig)
    assert config.server_host == "0.0.0.0"
    assert config.server_port == 8000
    assert config.log.level == "INFO"
    assert config.heartbeat.timeout_seconds == 30.0
    assert config.storage.sqlite_db_path == "data/chat.db"
    assert config.storage.redis_url == "redis://localhost:6379/0"
    assert config.tls.enabled is True
    assert config.tls.cert_file == "certs/server.pem"


@pytest.mark.unit
def test_load_server_config_with_overrides(
    monkeypatch: "MonkeyPatch", mock_valid_server_config: bytes
) -> None:
    """
    Test loading server configuration with provided overrides.

    Args:
        monkeypatch: Pytest fixture for patching functions/attributes
        mock_valid_server_config: Fixture providing test TOML content
    """
    # Mock the open function to return our test config
    monkeypatch.setattr("builtins.open", mock_open(read_data=mock_valid_server_config))

    # Override some config values
    overrides = {
        "server_port": 9000,
        "heartbeat": {"timeout_seconds": 60.0},
        "storage": {"sqlite_db_path": "custom/path.db"},
    }

    config = load_server_config(config_overrides=overrides)

    assert config.server_port == 9000
    assert config.heartbeat.timeout_seconds == 60.0
    assert config.storage.sqlite_db_path == "custom/path.db"
    # These should remain unchanged
    assert config.server_host == "0.0.0.0"


@pytest.mark.unit
def test_load_server_config_file_not_found(monkeypatch: "MonkeyPatch") -> None:
    """
    Test that FileNotFoundError is raised when the server config file doesn't exist.

    Args:
        monkeypatch: Pytest fixture for patching functions/attributes
    """

    # Mock open to raise FileNotFoundError
    def mock_open_raises(*args: Any, **kwargs: Any) -> None:
        raise FileNotFoundError(f"Mock file not found: {args[0]}")

    monkeypatch.setattr("builtins.open", mock_open_raises)

    with pytest.raises(FileNotFoundError):
        load_server_config()


@pytest.mark.unit
def test_load_invalid_toml(monkeypatch: "MonkeyPatch") -> None:
    """
    Test that an exception is raised when loading invalid TOML content.

    Args:
        monkeypatch: Pytest fixture for patching functions/attributes
    """
    invalid_toml = """
    server_host = "localhost"
    server_port = 8000
    # This line has invalid TOML syntax
    broken_line = = = =
    """
    monkeypatch.setattr("builtins.open", mock_open(read_data=invalid_toml))

    with pytest.raises(Exception):
        load_client_config()


@pytest.mark.unit
def test_custom_config_path(
    monkeypatch: "MonkeyPatch", mock_valid_client_config: bytes
) -> None:
    """
    Test loading config from a custom path.

    Args:
        monkeypatch: Pytest fixture for patching functions/attributes
        mock_valid_client_config: Fixture providing test TOML content
    """
    mock = mock_open(read_data=mock_valid_client_config)
    monkeypatch.setattr("builtins.open", mock)

    custom_path = "custom/config.toml"
    load_client_config(config_path=custom_path)

    # Check that open was called with the custom path
    mock.assert_called_once_with(custom_path, "rb")
