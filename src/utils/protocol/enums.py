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

    # Presence & Heartbeat (Message IDs: 401-499)
    HEARTBEAT_REQUEST = "HEARTBEAT_REQUEST"
    HEARTBEAT_RESPONSE = "HEARTBEAT_RESPONSE"
    USER_STATUS_UPDATE_NOTIFICATION = "USER_STATUS_UPDATE_NOTIFICATION"
    QUERY_USER_STATUS_REQUEST = "QUERY_USER_STATUS_REQUEST"
    QUERY_USER_STATUS_RESPONSE = "QUERY_USER_STATUS_RESPONSE"

    # Private Chat (Message IDs: 201-203)
    SEND_PRIVATE_CHAT_MESSAGE_REQUEST = "SEND_PRIVATE_CHAT_MESSAGE_REQUEST"
    RECEIVE_PRIVATE_CHAT_MESSAGE_NOTIFICATION = (
        "RECEIVE_PRIVATE_CHAT_MESSAGE_NOTIFICATION"
    )
    PRIVATE_CHAT_MESSAGE_SENT_ACK = "PRIVATE_CHAT_MESSAGE_SENT_ACK"
    RECALL_PRIVATE_CHAT_MESSAGE_REQUEST = "RECALL_PRIVATE_CHAT_MESSAGE_REQUEST"
    PRIVATE_CHAT_MESSAGE_RECALLED_ACK = "PRIVATE_CHAT_MESSAGE_RECALLED_ACK"
    RECEIVE_PRIVATE_CHAT_MESSAGE_RECALL_NOTIFICATION = (
        "RECEIVE_PRIVATE_CHAT_MESSAGE_RECALL_NOTIFICATION"
    )

    # # General Error (Message ID: 999)
    ERROR_RESPONSE = "ERROR_RESPONSE"
