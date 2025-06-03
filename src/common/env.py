"""
Environment variables and default configuration parameters for the chat application.

This module contains default values for various configuration parameters used throughout the application.
It also provides a centralized place to manage and override these settings.
"""

#########################
# Logging configuration #
#########################
DEFAULT_LOG_FILE_PATH = "logs/default_chat_app_{time:YYYY-MM-DD}.log"
DEFAULT_CONSOLE_LOG_LEVEL = "INFO"
DEFAULT_FILE_LOG_LEVEL = "DEBUG"
DEFAULT_LOG_ROTATION = "10 MB"  # Rotate log files when they reach this size
DEFAULT_LOG_RETENTION = "7 days"  # How long to keep old log files
DEFAULT_LOG_FORMAT = (
    "<green>{time:YYYY-MM-DD HH:mm:ss.SSS}</green> | "
    "<level>{level: <8}</level> | "
    "<cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> - <level>{message}</level>"
)

#########################
# Configuration paths   #
#########################
DEFAULT_CLIENT_CONFIG_PATH = "configs/client.toml"
DEFAULT_SERVER_CONFIG_PATH = "configs/server.toml"

#########################
# Network configuration #
#########################
HEADER_FORMAT = "!I"
MAX_PAYLOAD_LENGTH = 10 * 1024 * 1024  # 10 MB

#########################
# Server configuration #
#########################
DEFAULT_HEARTBEAT_TIMEOUT = 60  # seconds
DEFAULT_HEARTBEAT_CHECK_INTERVAL = 15  # seconds
DEFAULT_MAX_MESSAGE_SIZE = 1024 * 1024  # 1MB

#########################
# Streamlit UI configuration #
#########################
# --- Constants for polling ---
POLL_INTERVAL = 0.3  # Seconds to wait between polls
OPERATION_TIMEOUT_SECONDS = 30  # Seconds before an operation times out
DEFAULT_STREAMLIT_THEME = "solarized_light"
AUTO_REFRESH_INTERVAL = 1000  # milliseconds
AUTO_REFRESH_LIMIT = 100  # number of refreshes

#########################
# Encryption configuration #
#########################
PRIVATE_KEY_DIR = "keys"
DEFAULT_USERNAME = "anonymous"  # Note that this could be overridden by the environment variable WHISPER_USER

#########################
# Server Redis cache configuration #
#########################
TTL_USER_OBJECT = 3600  # 1 hour
TTL_MESSAGE_OBJECT = 1800  # 30 minutes
TTL_SESSION_OBJECT = 3600  # 1 hour
TTL_PREKEY_OBJECT = 3600  # 1 hour
NOT_FOUND_MARKER = "__NOTFOUND__"
