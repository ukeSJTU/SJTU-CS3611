"""
Common error codes and messages for the chat system.
These error codes align with the protocol specification and exception hierarchy.
"""

from enum import Enum
from typing import Dict, Optional, Union


class ErrorCode(Enum):
    """Standard error codes for the chat system."""

    # Protocol errors (1000-1999)
    UNKNOWN_ERROR = 1000
    INVALID_MESSAGE_HEADER = 1001
    INVALID_JSON_FORMAT = 1002
    MESSAGE_VALIDATION_FAILED = 1003
    UNEXPECTED_PARSING_ERROR = 1004
    UNSUPPORTED_MESSAGE_TYPE = 1010
    MESSAGE_TOO_LARGE = 1020
    PROTOCOL_VERSION_MISMATCH = 1030

    # Network errors (2000-2999)
    GENERAL_NETWORK_ERROR = 2001
    CONNECTION_TIMEOUT = 2002
    CONNECTION_RESET = 2003
    HOST_UNREACHABLE = 2004
    NETWORK_UNREACHABLE = 2005
    SEND_FAILURE = 2010
    RECEIVE_FAILURE = 2020
    CONNECTION_REFUSED = 2030

    # Authentication errors (3000-3999)
    GENERAL_AUTHENTICATION_ERROR = 3001
    INVALID_CREDENTIALS = 3002
    USER_NOT_FOUND = 3003
    ACCOUNT_LOCKED = 3004
    SESSION_EXPIRED = 3010
    TOKEN_INVALID = 3020
    INSUFFICIENT_PERMISSIONS = 3030

    # Business logic errors (4000-4999)
    GENERAL_BUSINESS_LOGIC_ERROR = 4001
    RESOURCE_NOT_FOUND = 4002
    RESOURCE_ALREADY_EXISTS = 4003
    USERNAME_ALREADY_TAKEN = 4010
    GROUP_NOT_FOUND = 4020
    USER_NOT_IN_GROUP = 4030
    MESSAGE_DELIVERY_FAILED = 4040
    RATE_LIMIT_EXCEEDED = 4050

    # Storage errors (5000-5999)
    GENERAL_STORAGE_ERROR = 5001
    DATABASE_CONNECTION_ERROR = 5002
    QUERY_EXECUTION_ERROR = 5003
    DATA_NOT_FOUND = 5010
    DATA_INTEGRITY_ERROR = 5020
    STORAGE_FULL = 5030
    SERIALIZATION_ERROR = 5040

    # Legacy aliases for backward compatibility
    SERVER_UNAVAILABLE = 2001  # Maps to GENERAL_NETWORK_ERROR
    NETWORK_ERROR = 2001  # Maps to GENERAL_NETWORK_ERROR
    REQUEST_TIMEOUT = 2002  # Maps to CONNECTION_TIMEOUT


# Standard error messages for common error codes
ERROR_MESSAGES: Dict[ErrorCode, str] = {
    # Protocol errors (1000-1999)
    ErrorCode.UNKNOWN_ERROR: "An unknown error occurred.",
    ErrorCode.INVALID_MESSAGE_HEADER: "Invalid message header format.",
    ErrorCode.INVALID_JSON_FORMAT: "Invalid JSON format.",
    ErrorCode.MESSAGE_VALIDATION_FAILED: "Message validation failed.",
    ErrorCode.UNEXPECTED_PARSING_ERROR: "Unexpected parsing error.",
    ErrorCode.UNSUPPORTED_MESSAGE_TYPE: "Unsupported message type.",
    ErrorCode.MESSAGE_TOO_LARGE: "Message too large.",
    ErrorCode.PROTOCOL_VERSION_MISMATCH: "Protocol version mismatch.",
    # Network errors (2000-2999)
    ErrorCode.GENERAL_NETWORK_ERROR: "General network error.",
    ErrorCode.CONNECTION_TIMEOUT: "Connection timeout.",
    ErrorCode.CONNECTION_RESET: "Connection reset or closed.",
    ErrorCode.HOST_UNREACHABLE: "Host unreachable.",
    ErrorCode.NETWORK_UNREACHABLE: "Network unreachable.",
    ErrorCode.SEND_FAILURE: "Send failure.",
    ErrorCode.RECEIVE_FAILURE: "Receive failure.",
    ErrorCode.CONNECTION_REFUSED: "Connection refused.",
    # Authentication errors (3000-3999)
    ErrorCode.GENERAL_AUTHENTICATION_ERROR: "General authentication error.",
    ErrorCode.INVALID_CREDENTIALS: "Invalid credentials.",
    ErrorCode.USER_NOT_FOUND: "User not found.",
    ErrorCode.ACCOUNT_LOCKED: "Account locked or disabled.",
    ErrorCode.SESSION_EXPIRED: "Session expired.",
    ErrorCode.TOKEN_INVALID: "Token invalid.",
    ErrorCode.INSUFFICIENT_PERMISSIONS: "Insufficient permissions.",
    # Business logic errors (4000-4999)
    ErrorCode.GENERAL_BUSINESS_LOGIC_ERROR: "General business logic error.",
    ErrorCode.RESOURCE_NOT_FOUND: "Resource not found.",
    ErrorCode.RESOURCE_ALREADY_EXISTS: "Resource already exists.",
    ErrorCode.USERNAME_ALREADY_TAKEN: "Username already taken.",
    ErrorCode.GROUP_NOT_FOUND: "Group not found.",
    ErrorCode.USER_NOT_IN_GROUP: "User not in group.",
    ErrorCode.MESSAGE_DELIVERY_FAILED: "Message delivery failed.",
    ErrorCode.RATE_LIMIT_EXCEEDED: "Rate limit exceeded.",
    # Storage errors (5000-5999)
    ErrorCode.GENERAL_STORAGE_ERROR: "General storage error.",
    ErrorCode.DATABASE_CONNECTION_ERROR: "Database connection error.",
    ErrorCode.QUERY_EXECUTION_ERROR: "Query execution error.",
    ErrorCode.DATA_NOT_FOUND: "Data not found.",
    ErrorCode.DATA_INTEGRITY_ERROR: "Data integrity error.",
    ErrorCode.STORAGE_FULL: "Storage full.",
    ErrorCode.SERIALIZATION_ERROR: "Serialization error.",
}


def get_error_message(
    code: Union[ErrorCode, int], custom_message: Optional[str] = None
) -> str:
    """
    Get a standard or custom error message for an error code.

    Args:
        code: The error code (ErrorCode enum or integer)
        custom_message: Optional custom message to use instead of standard message

    Returns:
        Error message string

    Raises:
        ValueError: If the error code is not recognized
    """
    if custom_message:
        return custom_message

    if isinstance(code, int):
        try:
            code = ErrorCode(code)
        except ValueError:
            return f"Error {code}: Unknown error code."

    message = ERROR_MESSAGES.get(code)
    if message is None:
        raise ValueError(f"Unknown error code: {code}")

    return message
