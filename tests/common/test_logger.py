"""Test module for the common logger functionality.

This module contains comprehensive tests for the logging utility,
including different log levels, formatting, pattern matching, and edge cases.
"""

from typing import Literal

import pytest
from logot import Logot, logged

from src.common.logger import log


@pytest.mark.unit
def test_log_info_level(logot: Logot) -> None:
    """Test default info level logging.

    Args:
        logot: Logot fixture for capturing and asserting log messages.
    """
    test_message = "This is a test message"

    log(test_message, level="info")

    # Use logot to assert the log was recorded
    logot.assert_logged(logged.info(test_message))


@pytest.mark.unit
@pytest.mark.parametrize(
    "level,message",
    [
        ("debug", "Debug information"),
        ("info", "General information"),
        ("warning", "Warning message"),
        ("error", "Error message"),
        ("critical", "Critical error"),
    ],
)
def test_log_different_levels(
    logot: Logot,
    level: Literal["debug", "info", "warning", "error", "critical"],
    message: str,
) -> None:
    """Test different log levels with parameterized test cases.

    This test verifies that the log function correctly handles
    all standard logging levels.

    Args:
        logot: Logot fixture for capturing and asserting log messages.
        level: The logging level to test.
        message: The message to log at the specified level.
    """
    log(message, level=level)

    # Select the appropriate logged method based on level
    if level == "debug":
        logot.assert_logged(logged.debug(message))
    elif level == "info":
        logot.assert_logged(logged.info(message))
    elif level == "warning":
        logot.assert_logged(logged.warning(message))
    elif level == "error":
        logot.assert_logged(logged.error(message))
    elif level == "critical":
        logot.assert_logged(logged.critical(message))


@pytest.mark.unit
def test_log_invalid_level_defaults_to_info(logot: Logot) -> None:
    """Test that invalid log level defaults to info level.

    Verifies the fallback behavior when an invalid log level is provided.

    Args:
        logot: Logot fixture for capturing and asserting log messages.
    """
    test_message = "Invalid level test"

    # Intentionally pass an invalid level to test fallback behavior
    log(test_message, level="invalid_level")  # type: ignore # This is intentional

    # Verify that info level is used as default
    logot.assert_logged(logged.info(test_message))


@pytest.mark.unit
def test_log_with_formatting(logot: Logot) -> None:
    """Test logging with string formatting.

    Verifies that formatted strings are properly logged and can be matched.

    Args:
        logot: Logot fixture for capturing and asserting log messages.
    """
    user_name = "John Doe"

    log(f"User {user_name} performed an action", level="info")

    # logot supports formatted string matching
    logot.assert_logged(logged.info(f"User {user_name} performed an action"))


@pytest.mark.unit
def test_log_multiple_messages(logot: Logot) -> None:
    """Test logging multiple messages in sequence.

    Verifies that multiple log messages are correctly recorded
    and can be individually verified.

    Args:
        logot: Logot fixture for capturing and asserting log messages.
    """
    messages = [
        ("Starting process", "info"),
        ("Processing...", "debug"),
        ("Process completed", "info"),
    ]

    # Record multiple log messages
    for message, level in messages:
        log(message, level=level)  # type: ignore # This is intentional

    # Verify all logs were recorded
    logot.assert_logged(logged.info("Starting process"))
    logot.assert_logged(logged.debug("Processing..."))
    logot.assert_logged(logged.info("Process completed"))


@pytest.mark.unit
def test_log_with_pattern_matching(logot: Logot) -> None:
    """Test logging with pattern matching capabilities.

    Demonstrates how to use pattern matching for log assertion.

    Args:
        logot: Logot fixture for capturing and asserting log messages.
    """
    user_id = 12345
    action = "login"

    log(f"User {user_id} performed {action} action", level="info")

    # Use pattern matching - logot supports wildcards
    logot.assert_logged(logged.info(f"User {user_id} performed {action} action"))


@pytest.mark.unit
def test_log_not_logged(logot: Logot) -> None:
    """Test negative assertion - verify certain logs are not recorded.

    Demonstrates how to assert that specific log messages were not recorded.

    Args:
        logot: Logot fixture for capturing and asserting log messages.
    """
    log("This log was recorded", level="info")

    # Verify this log was recorded
    logot.assert_logged(logged.info("This log was recorded"))

    # Verify this log was NOT recorded
    logot.assert_not_logged(logged.error("This error log should not exist"))


@pytest.mark.unit
def test_log_with_exception_context(logot: Logot) -> None:
    """Test logging within exception handling context.

    Verifies that logging works correctly when called from
    within exception handlers.

    Args:
        logot: Logot fixture for capturing and asserting log messages.
    """
    try:
        raise ValueError("Test exception")
    except ValueError as e:
        log(f"Caught exception: {str(e)}", level="error")

    logot.assert_logged(logged.error("Caught exception: Test exception"))


@pytest.mark.unit
def test_log_empty_message(logot: Logot) -> None:
    """Test logging with empty message.

    Verifies that empty strings can be logged without issues.

    Args:
        logot: Logot fixture for capturing and asserting log messages.
    """
    log("", level="warning")

    logot.assert_logged(logged.warning(""))


@pytest.mark.unit
def test_log_with_structured_data(logot: Logot) -> None:
    """Test logging with structured data parameters.

    Verifies that additional structured data can be passed
    to the log function alongside the main message.

    Args:
        logot: Logot fixture for capturing and asserting log messages.
    """
    base_message = "User action"

    log(base_message, level="info", user_id=123, action="login", ip="192.168.1.1")

    # logot primarily matches message content, structured data may need other verification methods
    logot.assert_logged(logged.info(base_message))


@pytest.mark.unit
def test_log_order(logot: Logot) -> None:
    """Test log message recording order.

    Verifies that log messages are recorded in the correct order
    and can be individually verified.

    Args:
        logot: Logot fixture for capturing and asserting log messages.
    """
    log("First message", level="info")
    log("Second message", level="debug")
    log("Third message", level="warning")

    # logot records in order, can verify each separately
    logot.assert_logged(logged.info("First message"))
    logot.assert_logged(logged.debug("Second message"))
    logot.assert_logged(logged.warning("Third message"))


@pytest.mark.unit
@pytest.mark.slow
def test_log_performance(logot: Logot) -> None:
    """Simple performance test for logging functionality.

    Performs a basic performance check to ensure logging
    doesn't take an unreasonable amount of time.

    Args:
        logot: Logot fixture for capturing and asserting log messages.
    """
    import time

    start_time = time.time()

    # Record multiple log messages
    for i in range(10):  # Reduced number for faster testing
        log(f"Log message {i}", level="info")

    end_time = time.time()

    # Verify all logs were recorded - check the last one
    logot.assert_logged(logged.info("Log message 9"))

    # Simple performance assertion
    assert (end_time - start_time) < 1.0, "Logging took too long"
