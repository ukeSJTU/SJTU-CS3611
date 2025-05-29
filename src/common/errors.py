"""
Common error codes and messages for the chat system.
These error codes align with the protocol specification.
"""

from enum import Enum
from typing import Dict, Optional, Union


class ErrorCode(Enum):
    """Standard error codes for the chat system."""

    # General errors (1000-1999)
    UNKNOWN_ERROR = 1000
    SERVER_UNAVAILABLE = 1001
    NETWORK_ERROR = 1002
    REQUEST_TIMEOUT = 1003


# Standard error messages for common error codes
ERROR_MESSAGES: Dict[ErrorCode, str] = {
    ErrorCode.UNKNOWN_ERROR: "An unknown error occurred.",
    ErrorCode.SERVER_UNAVAILABLE: "Server is unavailable.",
    ErrorCode.NETWORK_ERROR: "Network error occurred.",
    ErrorCode.REQUEST_TIMEOUT: "Request timed out.",
}


def get_error_message(
    code: Union[ErrorCode, int], custom_message: Optional[str] = None
) -> str:
    """
    Get a standard or custom error message for an error code.

    Args:
        code: The error code
        custom_message: Optional custom message to use instead of standard message

    Returns:
        Error message string
    """
    if custom_message:
        return custom_message

    if isinstance(code, int):
        code = ErrorCode(code)

    return ERROR_MESSAGES.get(code, f"Error {code.value}: No description available.")
