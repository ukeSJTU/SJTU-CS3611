import collections.abc
import tomllib
from typing import Any, Dict, Mapping, Optional

from pydantic import BaseModel, Field

from .env import DEFAULT_CLIENT_CONFIG_PATH, DEFAULT_SERVER_CONFIG_PATH
from .logger import logger


class LogConfig(BaseModel):
    """Configuration for logging."""

    level: str
    format: str
    rotation: str
    retention: str
    file_path: str


class HeartbeatConfig(BaseModel):
    """Configuration for heartbeat mechanism."""

    timeout_seconds: float
    check_interval_seconds: float


class StorageConfig(BaseModel):
    """Configuration for storage options."""

    sqlite_db_path: str
    redis_url: Optional[str] = None


class TLSClientConfig(BaseModel):
    """Configuration for client-side TLS."""

    enabled: bool = False
    ca_file: Optional[str] = None
    verify_cert: bool = False
    server_hostname: Optional[str] = "localhost"


class ClientConfig(BaseModel):
    """Configuration for the client."""

    server_host: str
    server_port: int
    log: LogConfig
    default_username: str = ""
    tls: TLSClientConfig = Field(default_factory=TLSClientConfig)


class TLSServerConfig(BaseModel):
    """Configuration for server-side TLS."""

    enabled: bool = False
    cert_file: Optional[str] = None
    key_file: Optional[str] = None


class ServerConfig(BaseModel):
    """Configuration for the server."""

    server_host: str
    server_port: int
    log: LogConfig
    heartbeat: HeartbeatConfig
    storage: StorageConfig
    tls: TLSServerConfig = Field(default_factory=TLSServerConfig)


def _deep_update(
    source: Dict[str, Any], overrides: Mapping[str, Any]
) -> Dict[str, Any]:
    """
    Recursively updates a dictionary with values from another dictionary.

    This function modifies `source` in place.

    Args:
        source: The dictionary to be updated.
        overrides: The dictionary providing the new values.

    Returns:
        The updated source dictionary.
    """
    for key, value in overrides.items():
        if (
            isinstance(value, collections.abc.Mapping)
            and key in source
            and isinstance(source[key], dict)
        ):
            _deep_update(source[key], value)  # type: ignore[arg-type]
        else:
            source[key] = value
    return source


def load_client_config(
    config_path: Optional[str] = None, config_overrides: Optional[Dict[str, Any]] = None
) -> ClientConfig:
    """
    Loads client configuration from TOML file and applies any overrides.

    Args:
        config_path: Path to the client config TOML file. If None, uses default path.
        config_overrides: Dictionary of config values to override from the file.

    Returns:
        ClientConfig object with merged configuration
    """
    config_path = config_path or DEFAULT_CLIENT_CONFIG_PATH

    try:
        with open(config_path, "rb") as f:
            config_dict = tomllib.load(f)

        # Apply any overrides before parsing into dataclasses
        if config_overrides:
            _deep_update(config_dict, config_overrides)
            logger.info(f"Applied client config overrides: {config_overrides}")

        # Convert nested dictionaries to proper dataclasses
        log_config = LogConfig(**config_dict.pop("log", {}))
        tls_client_config = TLSClientConfig(**config_dict.pop("tls", {}))

        # Remaining items in config_dict are for ClientConfig directly
        client_config = ClientConfig(
            **config_dict,
            log=log_config,
            tls=tls_client_config,
        )

        logger.info(
            f"Client configuration loaded: Server at {client_config.server_host}:{client_config.server_port}"
        )
        return client_config

    except FileNotFoundError:
        logger.error(f"Client config file not found: {config_path}")
        raise
    except Exception as e:
        logger.error(f"Error loading client config: {e}")
        raise


def load_server_config(
    config_path: Optional[str] = None, config_overrides: Optional[Dict[str, Any]] = None
) -> ServerConfig:
    """
    Loads server configuration from TOML file and applies any overrides.

    Args:
        config_path: Path to the server config TOML file. If None, uses default path.
        config_overrides: Dictionary of config values to override from the file.

    Returns:
        ServerConfig object with merged configuration
    """
    config_path = config_path or DEFAULT_SERVER_CONFIG_PATH

    try:
        with open(config_path, "rb") as f:
            config_dict = tomllib.load(f)

        # Apply any overrides before parsing into dataclasses
        if config_overrides:
            _deep_update(config_dict, config_overrides)
            logger.info(f"Applied server config overrides: {config_overrides}")

        # Convert nested dictionaries to proper dataclasses
        log_config = LogConfig(**config_dict.pop("log", {}))
        heartbeat_config = HeartbeatConfig(**config_dict.pop("heartbeat", {}))
        storage_config = StorageConfig(**config_dict.pop("storage", {}))
        tls_server_config = TLSServerConfig(**config_dict.pop("tls", {}))

        # Remaining items in config_dict are for ServerConfig directly
        server_config = ServerConfig(
            **config_dict,
            log=log_config,
            heartbeat=heartbeat_config,
            storage=storage_config,
            tls=tls_server_config,
        )

        logger.info(f"Server configuration loaded: {server_config}")
        return server_config

    except FileNotFoundError:
        logger.error(f"Server config file not found: {config_path}")
        raise
    except Exception as e:
        logger.error(f"Error loading server config: {e}")
        raise
