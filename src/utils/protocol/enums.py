"""
Protocol Enums

This module defines enumerations used throughout the chat protocol,
including message types and status values.
"""

from enum import Enum

__all__ = [
    "MessageType",
]


class MessageType(str, Enum):
    """
    Enum defining all message types supported by the chat protocol.

    Uses string values for better JSON compatibility and readability.
    Values match the protocol documentation specifications.
    Organized by functional category as per the protocol docs.
    """

    # Authentication & User Management (Message IDs: 101-199)
    REGISTER_REQUEST = "REGISTER_REQUEST"
    REGISTER_RESPONSE = "REGISTER_RESPONSE"
    LOGIN_REQUEST = "LOGIN_REQUEST"
    LOGIN_RESPONSE = "LOGIN_RESPONSE"
    LOGOUT_REQUEST = "LOGOUT_REQUEST"
    LOGOUT_RESPONSE = "LOGOUT_RESPONSE"

    # # General Error (Message ID: 999)
    ERROR_RESPONSE = "ERROR_RESPONSE"


# class ConversationType(str, Enum):
#     """
#     Enum defining conversation types for message history requests.
#     """

#     PRIVATE = "PRIVATE"
#     GROUP = "GROUP"


# class EncryptedContentType(str, Enum):
#     """
#     Enum defining encrypted content types for E2EE messages.
#     """

#     PREKEY = "prekey"
#     RATCHET = "ratchet"


# class ErrorCategory(str, Enum):
#     """
#     Enum defining error categories for error responses.
#     """

#     PROTOCOL = "PROTOCOL"
#     NETWORK = "NETWORK"
#     AUTHENTICATION = "AUTHENTICATION"
#     BUSINESS_LOGIC = "BUSINESS_LOGIC"
#     STORAGE = "STORAGE"
#     SERVER = "SERVER"
