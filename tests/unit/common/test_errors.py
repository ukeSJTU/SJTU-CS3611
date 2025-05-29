import pytest

from src.common.errors import ErrorCode, get_error_message


@pytest.mark.unit
@pytest.mark.parametrize(
    "error_code, expected_message",
    [
        (ErrorCode.UNKNOWN_ERROR, "An unknown error occurred."),
        (ErrorCode.SERVER_UNAVAILABLE, "Server is unavailable."),
        (ErrorCode.NETWORK_ERROR, "Network error occurred."),
        (ErrorCode.REQUEST_TIMEOUT, "Request timed out."),
    ],
    # TODO: we should add more error codes here when development is complete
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
        (1000, "An unknown error occurred."),
        (1001, "Server is unavailable."),
        (1002, "Network error occurred."),
        (1003, "Request timed out."),
    ],
    # TODO: we should add more error codes here when development is complete
)
def test_error_messages_with_int_codes(
    error_code_int: int, expected_message: str
) -> None:
    """Test that integer error codes are properly converted to ErrorCode enum."""
    assert get_error_message(error_code_int) == expected_message


@pytest.mark.unit
@pytest.mark.parametrize(
    "error_code, expected_message",
    [
        (ErrorCode.UNKNOWN_ERROR, "An unknown error occurred."),
        (ErrorCode.SERVER_UNAVAILABLE, "Server is unavailable."),
        (ErrorCode.NETWORK_ERROR, "Network error occurred."),
        (ErrorCode.REQUEST_TIMEOUT, "Request timed out."),
    ],
)
def test_get_error_message_standard(
    error_code: ErrorCode, expected_message: str
) -> None:
    """Test that standard error messages are returned correctly."""
    assert get_error_message(error_code) == expected_message


@pytest.mark.unit
def test_get_error_message_custom() -> None:
    """Test that custom error messages override standard messages."""
    custom_msg = "Custom error message"
    assert get_error_message(ErrorCode.UNKNOWN_ERROR, custom_msg) == custom_msg


@pytest.mark.unit
def test_get_error_message_unknown_code() -> None:
    """Test that an unknown error code raises a ValueError."""
    with pytest.raises(ValueError):
        dummy_code = ErrorCode(9999)
        get_error_message(dummy_code)
