"""
Logging configuration module for the chat application.

This module provides a centralized logging configuration using Loguru.
It offers a simple interface to setup and use logging throughout the application.

Functions:
    setup_logging: Configure Loguru with specified log levels, formats, and outputs.
    log: Helper function to log messages at various levels.

Usage:
    - Start up scripts should call setup_logging at the beginning of the program with argparse arguments(if any)
    - Other modules that want to log should use the log function with the appropriate level
"""

import sys
from typing import Literal

from loguru import logger

from .env import (
    DEFAULT_CONSOLE_LOG_LEVEL,
    DEFAULT_FILE_LOG_LEVEL,
    DEFAULT_LOG_FILE_PATH,
    DEFAULT_LOG_FORMAT,
    DEFAULT_LOG_RETENTION,
    DEFAULT_LOG_ROTATION,
)

# Flag to prevent multiple configurations
_is_configured = False


def setup_logging(  # pragma: no cover This does not need to be tested
    console_level: str = DEFAULT_CONSOLE_LOG_LEVEL,
    file_level: str = DEFAULT_FILE_LOG_LEVEL,
    file_path: str = DEFAULT_LOG_FILE_PATH,
    rotation: str = DEFAULT_LOG_ROTATION,
    retention: str = DEFAULT_LOG_RETENTION,
    log_format: str = DEFAULT_LOG_FORMAT,
    enable_console: bool = True,
    enable_file: bool = True,
):
    """
    Configure the Loguru logger with custom settings.

    This function should be called once at application startup to initialize logging.
    It configures both console and file outputs with appropriate log levels and formats.

    Args:
        console_level: Minimum level for console logging (DEBUG, INFO, WARNING, ERROR, CRITICAL)
        file_level: Minimum level for file logging (DEBUG, INFO, WARNING, ERROR, CRITICAL)
        file_path: Path where log files will be saved, can include time formatting
        rotation: When to rotate log files (size, time interval)
        retention: How long to keep old log files
        log_format: Format string for log messages
        enable_console: Whether to enable logging to console
        enable_file: Whether to enable logging to file
    """
    global _is_configured
    if _is_configured:
        logger.warning("Logger already configured. Skipping reconfiguration.")
        return

    logger.remove()  # Remove default handlers, if any (especially important if reconfiguring)

    if enable_console:
        logger.add(
            sys.stderr,
            level=console_level.upper(),
            format=log_format,
            colorize=True,  # Enable colors for console output
            backtrace=True,  # Better tracebacks
            diagnose=True,  # More detailed error info for exceptions
        )
        logger.info(f"Console logging enabled at level: {console_level.upper()}")

    if enable_file:
        try:
            logger.add(
                file_path,
                level=file_level.upper(),
                format=log_format,
                rotation=rotation,
                retention=retention,
                encoding="utf-8",  # Ensure UTF-8 encoding for log files
                enqueue=True,  # Make file logging asynchronous (safer for multi-threaded/async apps)
                backtrace=True,  # Better tracebacks
                diagnose=True,  # More detailed error info for exceptions
            )
            logger.info(
                f"File logging enabled at level: {file_level.upper()} to {file_path}"
            )
        except Exception as e:
            logger.error(f"Failed to configure file logging to {file_path}: {e}")
            logger.info("File logging is disabled due to an error.")

    _is_configured = True
    logger.info("Logging setup complete.")


def log(
    message: str,
    level: Literal["debug", "info", "warning", "error", "critical"] = "info",
    *args,
    **kwargs,
):
    """
    Log a message with the specified level.

    This is a convenience wrapper around Loguru's logger functions that allows
    specifying the log level as a parameter rather than calling different methods.

    Args:
        message: The message to log
        level: Log level (debug, info, warning, error, critical)
        *args: Additional positional arguments passed to the logger
        **kwargs: Additional keyword arguments passed to the logger
    """
    if level == "debug":
        logger.debug(message, *args, **kwargs)
    elif level == "info":
        logger.info(message, *args, **kwargs)
    elif level == "warning":
        logger.warning(message, *args, **kwargs)
    elif level == "error":
        logger.error(message, *args, **kwargs)
    elif level == "critical":
        logger.critical(message, *args, **kwargs)
    else:
        logger.info(message, *args, **kwargs)
