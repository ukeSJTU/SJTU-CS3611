"""
Exception hierarchy for the Chat Application.

This module defines a comprehensive exception hierarchy that can be used throughout
the application for consistent error handling and reporting.

Base structure:
- ChatAppException: Base exception for all app-specific errors
    - ProtocolError: Message format and protocol errors (1000-1999)
    - NetworkError: Connection and transport errors (2000-2999)
    - AuthenticationError: Login and authentication errors (3000-3999)
    - BusinessLogicError: Application logic and rule violations (4000-4999)
    - StorageError: Data persistence and storage errors (5000-5999)

Each error type has a unique error code to help with debugging and client-side handling.
"""


class ChatAppException(Exception):
    """Base exception class for all custom exceptions in the Chat Application."""

    def __init__(self, message: str, error_code: int | None = None):
        super().__init__(message)
        self.message = message
        self.error_code = error_code  # Optional: for more specific error handling

    def __str__(self):
        if self.error_code:
            return f"[Code {self.error_code}] {self.message}"
        return self.message


class ProtocolError(ChatAppException):
    """
    Exception raised for errors in the communication protocol.

    Error codes (1000-1999):
    - 1001: Invalid message header format
    - 1002: Invalid JSON format
    - 1003: Message validation failed
    - 1004: Unexpected parsing error
    - 1010: Unsupported message type
    - 1020: Message too large
    - 1030: Protocol version mismatch
    """

    def __init__(self, message: str, error_code: int = 1001):
        super().__init__(message, error_code)


class NetworkError(ChatAppException):
    """
    Exception raised for network-related errors.

    Error codes (2000-2999):
    - 2001: General network error
    - 2002: Connection timeout
    - 2003: Connection reset/closed
    - 2004: Host unreachable
    - 2005: Network unreachable
    - 2010: Send failure
    - 2020: Receive failure
    - 2030: Connection refused
    """

    def __init__(self, message: str, error_code: int = 2001):
        super().__init__(message, error_code)


class AuthenticationError(ChatAppException):
    """
    Exception raised for authentication failures.

    Error codes (3000-3999):
    - 3001: General authentication error
    - 3002: Invalid credentials
    - 3003: User not found
    - 3004: Account locked/disabled
    - 3010: Session expired
    - 3020: Token invalid
    - 3030: Insufficient permissions
    """

    def __init__(self, message: str, error_code: int = 3001):
        super().__init__(message, error_code)


class BusinessLogicError(ChatAppException):
    """
    Exception raised for errors in server-side business logic or rule violations.

    Error codes (4000-4999):
    - 4001: General business logic error
    - 4002: Resource not found
    - 4003: Resource already exists
    - 4010: Username already taken
    - 4020: Group not found
    - 4030: User not in group
    - 4040: Message delivery failed
    - 4050: Rate limit exceeded
    """

    def __init__(self, message: str, error_code: int = 4001):
        super().__init__(message, error_code)


class StorageError(ChatAppException):
    """
    Exception raised for errors related to data storage operations.

    Error codes (5000-5999):
    - 5001: General storage error
    - 5002: Database connection error
    - 5003: Query execution error
    - 5010: Data not found
    - 5020: Data integrity error
    - 5030: Storage full
    - 5040: Serialization error
    """

    def __init__(self, message: str, error_code: int = 5001):
        super().__init__(message, error_code)
