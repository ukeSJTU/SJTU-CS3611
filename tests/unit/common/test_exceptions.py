import pytest

from src.common.exceptions import (
    AuthenticationError,
    BusinessLogicError,
    ChatAppException,
    NetworkError,
    ProtocolError,
    StorageError,
)


class TestChatAppException:
    """Test the base ChatAppException class."""

    @pytest.mark.unit
    def test_basic_exception_creation(self) -> None:
        """Test creating a basic exception with just a message."""
        message = "Test error message"
        exc = ChatAppException(message)

        assert exc.message == message
        assert exc.error_code is None
        assert str(exc) == message

    @pytest.mark.unit
    def test_exception_with_error_code(self) -> None:
        """Test creating an exception with both message and error code."""
        message = "Test error with code"
        error_code = 1000
        exc = ChatAppException(message, error_code)

        assert exc.message == message
        assert exc.error_code == error_code
        assert str(exc) == f"[Code {error_code}] {message}"

    @pytest.mark.unit
    def test_exception_inheritance(self) -> None:
        """Test that ChatAppException inherits from Exception."""
        exc = ChatAppException("test")
        assert isinstance(exc, Exception)

    @pytest.mark.unit
    def test_exception_args(self) -> None:
        """Test that the exception message is properly passed to the base Exception."""
        message = "Test message"
        exc = ChatAppException(message)
        assert exc.args == (message,)


class TestProtocolError:
    """Test the ProtocolError exception class."""

    @pytest.mark.unit
    def test_default_error_code(self) -> None:
        """Test that ProtocolError has the correct default error code."""
        message = "Protocol error"
        exc = ProtocolError(message)

        assert exc.message == message
        assert exc.error_code == 1001
        assert str(exc) == f"[Code 1001] {message}"

    @pytest.mark.unit
    def test_custom_error_code(self) -> None:
        """Test ProtocolError with a custom error code."""
        message = "Custom protocol error"
        error_code = 1010
        exc = ProtocolError(message, error_code)

        assert exc.message == message
        assert exc.error_code == error_code
        assert str(exc) == f"[Code {error_code}] {message}"

    @pytest.mark.unit
    def test_inheritance(self) -> None:
        """Test that ProtocolError inherits from ChatAppException."""
        exc = ProtocolError("test")
        assert isinstance(exc, ChatAppException)
        assert isinstance(exc, Exception)

    @pytest.mark.unit
    @pytest.mark.parametrize("error_code", [1001, 1002, 1003, 1004, 1010, 1020, 1030])
    def test_valid_protocol_error_codes(self, error_code: int) -> None:
        """Test ProtocolError with various valid error codes from the protocol range."""
        message = f"Protocol error {error_code}"
        exc = ProtocolError(message, error_code)
        assert exc.error_code == error_code


class TestNetworkError:
    """Test the NetworkError exception class."""

    @pytest.mark.unit
    def test_default_error_code(self) -> None:
        """Test that NetworkError has the correct default error code."""
        message = "Network error"
        exc = NetworkError(message)

        assert exc.message == message
        assert exc.error_code == 2001
        assert str(exc) == f"[Code 2001] {message}"

    @pytest.mark.unit
    def test_custom_error_code(self) -> None:
        """Test NetworkError with a custom error code."""
        message = "Connection timeout"
        error_code = 2002
        exc = NetworkError(message, error_code)

        assert exc.message == message
        assert exc.error_code == error_code
        assert str(exc) == f"[Code {error_code}] {message}"

    @pytest.mark.unit
    def test_inheritance(self) -> None:
        """Test that NetworkError inherits from ChatAppException."""
        exc = NetworkError("test")
        assert isinstance(exc, ChatAppException)
        assert isinstance(exc, Exception)

    @pytest.mark.unit
    @pytest.mark.parametrize(
        "error_code", [2001, 2002, 2003, 2004, 2005, 2010, 2020, 2030]
    )
    def test_valid_network_error_codes(self, error_code: int) -> None:
        """Test NetworkError with various valid error codes from the network range."""
        message = f"Network error {error_code}"
        exc = NetworkError(message, error_code)
        assert exc.error_code == error_code


class TestAuthenticationError:
    """Test the AuthenticationError exception class."""

    @pytest.mark.unit
    def test_default_error_code(self) -> None:
        """Test that AuthenticationError has the correct default error code."""
        message = "Authentication failed"
        exc = AuthenticationError(message)

        assert exc.message == message
        assert exc.error_code == 3001
        assert str(exc) == f"[Code 3001] {message}"

    @pytest.mark.unit
    def test_custom_error_code(self) -> None:
        """Test AuthenticationError with a custom error code."""
        message = "Invalid credentials"
        error_code = 3002
        exc = AuthenticationError(message, error_code)

        assert exc.message == message
        assert exc.error_code == error_code
        assert str(exc) == f"[Code {error_code}] {message}"

    @pytest.mark.unit
    def test_inheritance(self) -> None:
        """Test that AuthenticationError inherits from ChatAppException."""
        exc = AuthenticationError("test")
        assert isinstance(exc, ChatAppException)
        assert isinstance(exc, Exception)

    @pytest.mark.unit
    @pytest.mark.parametrize("error_code", [3001, 3002, 3003, 3004, 3010, 3020, 3030])
    def test_valid_authentication_error_codes(self, error_code: int) -> None:
        """Test AuthenticationError with various valid error codes from the auth range."""
        message = f"Auth error {error_code}"
        exc = AuthenticationError(message, error_code)
        assert exc.error_code == error_code


class TestBusinessLogicError:
    """Test the BusinessLogicError exception class."""

    @pytest.mark.unit
    def test_default_error_code(self) -> None:
        """Test that BusinessLogicError has the correct default error code."""
        message = "Business logic error"
        exc = BusinessLogicError(message)

        assert exc.message == message
        assert exc.error_code == 4001
        assert str(exc) == f"[Code 4001] {message}"

    @pytest.mark.unit
    def test_custom_error_code(self) -> None:
        """Test BusinessLogicError with a custom error code."""
        message = "Resource not found"
        error_code = 4002
        exc = BusinessLogicError(message, error_code)

        assert exc.message == message
        assert exc.error_code == error_code
        assert str(exc) == f"[Code {error_code}] {message}"

    @pytest.mark.unit
    def test_inheritance(self) -> None:
        """Test that BusinessLogicError inherits from ChatAppException."""
        exc = BusinessLogicError("test")
        assert isinstance(exc, ChatAppException)
        assert isinstance(exc, Exception)

    @pytest.mark.unit
    @pytest.mark.parametrize(
        "error_code", [4001, 4002, 4003, 4010, 4020, 4030, 4040, 4050]
    )
    def test_valid_business_logic_error_codes(self, error_code: int) -> None:
        """Test BusinessLogicError with various valid error codes from the business range."""
        message = f"Business error {error_code}"
        exc = BusinessLogicError(message, error_code)
        assert exc.error_code == error_code


class TestStorageError:
    """Test the StorageError exception class."""

    @pytest.mark.unit
    def test_default_error_code(self) -> None:
        """Test that StorageError has the correct default error code."""
        message = "Storage error"
        exc = StorageError(message)

        assert exc.message == message
        assert exc.error_code == 5001
        assert str(exc) == f"[Code 5001] {message}"

    @pytest.mark.unit
    def test_custom_error_code(self) -> None:
        """Test StorageError with a custom error code."""
        message = "Database connection failed"
        error_code = 5002
        exc = StorageError(message, error_code)

        assert exc.message == message
        assert exc.error_code == error_code
        assert str(exc) == f"[Code {error_code}] {message}"

    @pytest.mark.unit
    def test_inheritance(self) -> None:
        """Test that StorageError inherits from ChatAppException."""
        exc = StorageError("test")
        assert isinstance(exc, ChatAppException)
        assert isinstance(exc, Exception)

    @pytest.mark.unit
    @pytest.mark.parametrize("error_code", [5001, 5002, 5003, 5010, 5020, 5030, 5040])
    def test_valid_storage_error_codes(self, error_code: int) -> None:
        """Test StorageError with various valid error codes from the storage range."""
        message = f"Storage error {error_code}"
        exc = StorageError(message, error_code)
        assert exc.error_code == error_code


class TestExceptionInteroperability:
    """Test how exceptions work together and can be caught properly."""

    @pytest.mark.unit
    def test_catch_specific_exception(self) -> None:
        """Test that specific exceptions can be caught by their type."""
        with pytest.raises(ProtocolError) as exc_info:
            raise ProtocolError("Test protocol error", 1002)

        assert exc_info.value.error_code == 1002
        assert "Test protocol error" in str(exc_info.value)

    @pytest.mark.unit
    def test_catch_base_exception(self) -> None:
        """Test that specific exceptions can be caught as ChatAppException."""
        with pytest.raises(ChatAppException) as exc_info:
            raise NetworkError("Test network error", 2003)

        assert exc_info.value.error_code == 2003
        assert isinstance(exc_info.value, NetworkError)

    @pytest.mark.unit
    @pytest.mark.parametrize(
        "exception_class, default_code",
        [
            (ProtocolError, 1001),
            (NetworkError, 2001),
            (AuthenticationError, 3001),
            (BusinessLogicError, 4001),
            (StorageError, 5001),
        ],
    )
    def test_all_exception_defaults(self, exception_class, default_code: int) -> None:
        """Test that all exception classes have correct default error codes."""
        exc = exception_class("test message")
        assert exc.error_code == default_code

    @pytest.mark.unit
    def test_exception_raising_and_catching(self) -> None:
        """Test a realistic scenario of raising and catching exceptions."""

        def risky_operation(error_type: str) -> None:
            if error_type == "protocol":
                raise ProtocolError("Invalid message format", 1002)
            elif error_type == "network":
                raise NetworkError("Connection failed", 2002)
            elif error_type == "auth":
                raise AuthenticationError("Login failed", 3002)
            elif error_type == "business":
                raise BusinessLogicError("User not found", 4002)
            elif error_type == "storage":
                raise StorageError("Database error", 5002)

        # Test each exception type
        with pytest.raises(ProtocolError):
            risky_operation("protocol")

        with pytest.raises(NetworkError):
            risky_operation("network")

        with pytest.raises(AuthenticationError):
            risky_operation("auth")

        with pytest.raises(BusinessLogicError):
            risky_operation("business")

        with pytest.raises(StorageError):
            risky_operation("storage")
