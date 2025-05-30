import pytest

from src.common.errors import ErrorCode, get_error_message


@pytest.mark.unit
@pytest.mark.parametrize(
    "error_code, expected_message",
    [
        # Protocol errors
        (ErrorCode.UNKNOWN_ERROR, "An unknown error occurred."),
        (ErrorCode.INVALID_MESSAGE_HEADER, "Invalid message header format."),
        (ErrorCode.INVALID_JSON_FORMAT, "Invalid JSON format."),
        (ErrorCode.MESSAGE_VALIDATION_FAILED, "Message validation failed."),
        (ErrorCode.UNEXPECTED_PARSING_ERROR, "Unexpected parsing error."),
        (ErrorCode.UNSUPPORTED_MESSAGE_TYPE, "Unsupported message type."),
        (ErrorCode.MESSAGE_TOO_LARGE, "Message too large."),
        (ErrorCode.PROTOCOL_VERSION_MISMATCH, "Protocol version mismatch."),
        # Network errors
        (ErrorCode.GENERAL_NETWORK_ERROR, "General network error."),
        (ErrorCode.CONNECTION_TIMEOUT, "Connection timeout."),
        (ErrorCode.CONNECTION_RESET, "Connection reset or closed."),
        (ErrorCode.HOST_UNREACHABLE, "Host unreachable."),
        (ErrorCode.NETWORK_UNREACHABLE, "Network unreachable."),
        (ErrorCode.SEND_FAILURE, "Send failure."),
        (ErrorCode.RECEIVE_FAILURE, "Receive failure."),
        (ErrorCode.CONNECTION_REFUSED, "Connection refused."),
        # Authentication errors
        (ErrorCode.GENERAL_AUTHENTICATION_ERROR, "General authentication error."),
        (ErrorCode.INVALID_CREDENTIALS, "Invalid credentials."),
        (ErrorCode.USER_NOT_FOUND, "User not found."),
        (ErrorCode.ACCOUNT_LOCKED, "Account locked or disabled."),
        (ErrorCode.SESSION_EXPIRED, "Session expired."),
        (ErrorCode.TOKEN_INVALID, "Token invalid."),
        (ErrorCode.INSUFFICIENT_PERMISSIONS, "Insufficient permissions."),
        # Business logic errors
        (ErrorCode.GENERAL_BUSINESS_LOGIC_ERROR, "General business logic error."),
        (ErrorCode.RESOURCE_NOT_FOUND, "Resource not found."),
        (ErrorCode.RESOURCE_ALREADY_EXISTS, "Resource already exists."),
        (ErrorCode.USERNAME_ALREADY_TAKEN, "Username already taken."),
        (ErrorCode.GROUP_NOT_FOUND, "Group not found."),
        (ErrorCode.USER_NOT_IN_GROUP, "User not in group."),
        (ErrorCode.MESSAGE_DELIVERY_FAILED, "Message delivery failed."),
        (ErrorCode.RATE_LIMIT_EXCEEDED, "Rate limit exceeded."),
        # Storage errors
        (ErrorCode.GENERAL_STORAGE_ERROR, "General storage error."),
        (ErrorCode.DATABASE_CONNECTION_ERROR, "Database connection error."),
        (ErrorCode.QUERY_EXECUTION_ERROR, "Query execution error."),
        (ErrorCode.DATA_NOT_FOUND, "Data not found."),
        (ErrorCode.DATA_INTEGRITY_ERROR, "Data integrity error."),
        (ErrorCode.STORAGE_FULL, "Storage full."),
        (ErrorCode.SERIALIZATION_ERROR, "Serialization error."),
    ],
)
def test_error_messages_parametrized(
    error_code: ErrorCode, expected_message: str
) -> None:
    """Test multiple error codes and their messages using parametrization."""
    assert get_error_message(error_code) == expected_message


@pytest.mark.unit
@pytest.mark.parametrize(
    "error_code_int, expected_message",
    [
        # Protocol errors
        (1000, "An unknown error occurred."),
        (1001, "Invalid message header format."),
        (1002, "Invalid JSON format."),
        (1003, "Message validation failed."),
        (1004, "Unexpected parsing error."),
        (1010, "Unsupported message type."),
        (1020, "Message too large."),
        (1030, "Protocol version mismatch."),
        # Network errors
        (2001, "General network error."),
        (2002, "Connection timeout."),
        (2003, "Connection reset or closed."),
        (2004, "Host unreachable."),
        (2005, "Network unreachable."),
        (2010, "Send failure."),
        (2020, "Receive failure."),
        (2030, "Connection refused."),
        # Authentication errors
        (3001, "General authentication error."),
        (3002, "Invalid credentials."),
        (3003, "User not found."),
        (3004, "Account locked or disabled."),
        (3010, "Session expired."),
        (3020, "Token invalid."),
        (3030, "Insufficient permissions."),
        # Business logic errors
        (4001, "General business logic error."),
        (4002, "Resource not found."),
        (4003, "Resource already exists."),
        (4010, "Username already taken."),
        (4020, "Group not found."),
        (4030, "User not in group."),
        (4040, "Message delivery failed."),
        (4050, "Rate limit exceeded."),
        # Storage errors
        (5001, "General storage error."),
        (5002, "Database connection error."),
        (5003, "Query execution error."),
        (5010, "Data not found."),
        (5020, "Data integrity error."),
        (5030, "Storage full."),
        (5040, "Serialization error."),
    ],
)
def test_error_messages_with_int_codes(
    error_code_int: int, expected_message: str
) -> None:
    """Test that integer error codes are properly converted to ErrorCode enum."""
    assert get_error_message(error_code_int) == expected_message


@pytest.mark.unit
def test_get_error_message_custom() -> None:
    """Test that custom error messages override standard messages."""
    custom_msg = "Custom error message"
    assert get_error_message(ErrorCode.UNKNOWN_ERROR, custom_msg) == custom_msg
    assert get_error_message(ErrorCode.INVALID_CREDENTIALS, custom_msg) == custom_msg


@pytest.mark.unit
def test_get_error_message_unknown_code() -> None:
    """Test that an unknown error code raises a ValueError when creating ErrorCode enum."""
    # Test that creating an invalid ErrorCode raises ValueError
    with pytest.raises(ValueError, match="is not a valid ErrorCode"):
        ErrorCode(9999)


@pytest.mark.unit
def test_get_error_message_unknown_int_code() -> None:
    """Test that an unknown integer error code returns a descriptive message."""
    result = get_error_message(9999)
    assert result == "Error 9999: Unknown error code."
