"""
Chat Protocol Implementation

This module provides a complete implementation of the chat system protocol
as defined in the project documentation. It includes all message types,
payload definitions, and utility functions for message serialization and
deserialization.

The protocol follows a strict specification with:
- Type-safe Pydantic models for all messages
- Discriminated unions for automatic message parsing
- JSON payload with common envelope structure

Note: Network frame handling (4-byte headers, socket operations) is provided
by src.common.network module, not here.

Usage:
    from src.utils.protocol import MessageType, AnyMessage, json2message

    # Parse incoming JSON message
    message = json2message(json_string)

    # Create a specific message
    login_request = LoginRequestMessage(
        type=MessageType.LOGIN_REQUEST,
        payload=LoginRequestPayload(username="user", password="pass")
    )
"""

# Import all enums and types
from .enums import MessageType

# Import all message envelope classes
from .messages import (
    BaseMessageEnvelope,
    ErrorResponseMessage,
    HeartbeatRequestMessage,
    HeartbeatResponseMessage,
    LoginRequestMessage,
    LoginResponseMessage,
    LogoutRequestMessage,
    LogoutResponseMessage,
    PrivateChatMessageSentAckMessage,
    QueryUserStatusRequestMessage,
    QueryUserStatusResponseMessage,
    ReceivePrivateChatMessageNotificationMessage,
    RegisterRequestMessage,
    RegisterResponseMessage,
    SendPrivateChatMessageRequestMessage,
    UserStatusUpdateNotificationMessage,
)

# Import all payload classes and helper models
from .payloads import (
    ErrorResponsePayload,
    HeartbeatRequestPayload,
    HeartbeatResponsePayload,
    LoginRequestPayload,
    LoginResponsePayload,
    LogoutRequestPayload,
    LogoutResponsePayload,
    PrivateChatMessageSentAckPayload,
    QueryUserStatusRequestPayload,
    QueryUserStatusResponsePayload,
    ReceivePrivateChatMessageNotificationPayload,
    RegisterRequestPayload,
    RegisterResponsePayload,
    SendPrivateChatMessageRequestPayload,
    UserStatusUpdateNotificationPayload,
)

# Import union types and utilities
from .unions import AnyMessage
from .utils import (
    dict2message,
    json2message,
    message2dict,
    message2json,
    process_incoming_json_string,
)

# Export all public interfaces
__all__ = [
    # Core types
    "MessageType",
    "AnyMessage",
    # Utility functions
    "json2message",
    "message2json",
    "dict2message",
    "message2dict",
    "process_incoming_json_string",
    # Base classes
    "BaseMessageEnvelope",
    # Authentication & User Management
    "RegisterRequestPayload",
    "RegisterResponsePayload",
    "RegisterRequestMessage",
    "RegisterResponseMessage",
    "LoginRequestPayload",
    "LoginResponsePayload",
    "LoginRequestMessage",
    "LoginResponseMessage",
    "LogoutRequestPayload",
    "LogoutResponsePayload",
    "LogoutRequestMessage",
    "LogoutResponseMessage",
    # Presence & Heartbeat
    "HeartbeatRequestPayload",
    "HeartbeatResponsePayload",
    "UserStatusUpdateNotificationPayload",
    "QueryUserStatusRequestPayload",
    "QueryUserStatusResponsePayload",
    "HeartbeatRequestMessage",
    "HeartbeatResponseMessage",
    "UserStatusUpdateNotificationMessage",
    "QueryUserStatusRequestMessage",
    "QueryUserStatusResponseMessage",
    # Private Chat
    "SendPrivateChatMessageRequestPayload",
    "PrivateChatMessageSentAckPayload",
    "ReceivePrivateChatMessageNotificationPayload",
    "SendPrivateChatMessageRequestMessage",
    "PrivateChatMessageSentAckMessage",
    "ReceivePrivateChatMessageNotificationMessage",
    # Error Handling
    "ErrorResponsePayload",
    "ErrorResponseMessage",
]
