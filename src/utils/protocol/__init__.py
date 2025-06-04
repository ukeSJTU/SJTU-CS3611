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
    AddUserToGroupRequestMessage,
    AddUserToGroupResponseMessage,
    BaseMessageEnvelope,
    CreateGroupRequestMessage,
    CreateGroupResponseMessage,
    ErrorResponseMessage,
    GetGroupsRequestMessage,
    GetGroupsResponseMessage,
    GroupChatMessageRecalledAckMessage,
    GroupChatMessageRecallNotificationMessage,
    GroupInfoUpdatedNotificationMessage,
    HeartbeatRequestMessage,
    HeartbeatResponseMessage,
    JoinGroupRequestMessage,
    JoinGroupResponseMessage,
    LeaveGroupRequestMessage,
    LeaveGroupResponseMessage,
    LoginRequestMessage,
    LoginResponseMessage,
    LogoutRequestMessage,
    LogoutResponseMessage,
    PrivateChatMessageRecallAckMessage,
    PrivateChatMessageSentAckMessage,
    QueryUserStatusRequestMessage,
    QueryUserStatusResponseMessage,
    RecallGroupChatMessageRequestMessage,
    RecallPrivateChatMessageRequestMessage,
    ReceiveGroupChatMessageNotificationMessage,
    ReceivePrivateChatMessageNotificationMessage,
    ReceivePrivateChatMessageRecallNotificationMessage,
    RegisterRequestMessage,
    RegisterResponseMessage,
    RemoveUserFromGroupRequestMessage,
    RemoveUserFromGroupResponseMessage,
    SendGroupChatMessageAckMessage,
    SendGroupChatMessageRequestMessage,
    SendPrivateChatMessageRequestMessage,
    UpdateGroupInfoRequestMessage,
    UpdateGroupInfoResponseMessage,
    UserAddedToGroupNotificationMessage,
    UserJoinedGroupNotificationMessage,
    UserLeftGroupNotificationMessage,
    UserRemovedFromGroupNotificationMessage,
    UserStatusUpdateNotificationMessage,
)

# Import all payload classes and helper models
from .payloads import (
    AddUserToGroupRequestPayload,
    AddUserToGroupResponsePayload,
    CreateGroupRequestPayload,
    CreateGroupResponsePayload,
    ErrorResponsePayload,
    GetGroupsRequestPayload,
    GetGroupsResponsePayload,
    GroupChatMessageRecalledAckPayload,
    GroupChatMessageRecallNotificationPayload,
    GroupInfo,
    GroupInfoUpdatedNotificationPayload,
    HeartbeatRequestPayload,
    HeartbeatResponsePayload,
    JoinGroupRequestPayload,
    JoinGroupResponsePayload,
    LeaveGroupRequestPayload,
    LeaveGroupResponsePayload,
    LoginRequestPayload,
    LoginResponsePayload,
    LogoutRequestPayload,
    LogoutResponsePayload,
    PrivateChatMessageRecallAckPayload,
    PrivateChatMessageSentAckPayload,
    QueryUserStatusRequestPayload,
    QueryUserStatusResponsePayload,
    RecallGroupChatMessageRequestPayload,
    RecallPrivateChatMessageRequestPayload,
    ReceiveGroupChatMessageNotificationPayload,
    ReceivePrivateChatMessageNotificationPayload,
    ReceivePrivateChatMessageRecallNotificationPayload,
    RegisterRequestPayload,
    RegisterResponsePayload,
    RemoveUserFromGroupRequestPayload,
    RemoveUserFromGroupResponsePayload,
    SendGroupChatMessageAckPayload,
    SendGroupChatMessageRequestPayload,
    SendPrivateChatMessageRequestPayload,
    UpdateGroupInfoRequestPayload,
    UpdateGroupInfoResponsePayload,
    UserAddedToGroupNotificationPayload,
    UserJoinedGroupNotificationPayload,
    UserLeftGroupNotificationPayload,
    UserRemovedFromGroupNotificationPayload,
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
    "RecallPrivateChatMessageRequestPayload",
    "PrivateChatMessageRecallAckPayload",
    "ReceivePrivateChatMessageRecallNotificationPayload",
    "SendPrivateChatMessageRequestMessage",
    "PrivateChatMessageSentAckMessage",
    "ReceivePrivateChatMessageNotificationMessage",
    "RecallPrivateChatMessageRequestMessage",
    "PrivateChatMessageRecallAckMessage",
    "ReceivePrivateChatMessageRecallNotificationMessage",
    # Group Chat
    "CreateGroupRequestPayload",
    "CreateGroupResponsePayload",
    "UpdateGroupInfoRequestPayload",
    "UpdateGroupInfoResponsePayload",
    "GroupInfoUpdatedNotificationPayload",
    "JoinGroupRequestPayload",
    "JoinGroupResponsePayload",
    "UserJoinedGroupNotificationPayload",
    "LeaveGroupRequestPayload",
    "LeaveGroupResponsePayload",
    "UserLeftGroupNotificationPayload",
    "GetGroupsRequestPayload",
    "GetGroupsResponsePayload",
    "GroupInfo",
    "SendGroupChatMessageRequestPayload",
    "SendGroupChatMessageAckPayload",
    "ReceiveGroupChatMessageNotificationPayload",
    "RecallGroupChatMessageRequestPayload",
    "GroupChatMessageRecalledAckPayload",
    "GroupChatMessageRecallNotificationPayload",
    "AddUserToGroupRequestPayload",
    "AddUserToGroupResponsePayload",
    "UserAddedToGroupNotificationPayload",
    "RemoveUserFromGroupRequestPayload",
    "RemoveUserFromGroupResponsePayload",
    "UserRemovedFromGroupNotificationPayload",
    "CreateGroupRequestMessage",
    "CreateGroupResponseMessage",
    "UpdateGroupInfoRequestMessage",
    "UpdateGroupInfoResponseMessage",
    "GroupInfoUpdatedNotificationMessage",
    "JoinGroupRequestMessage",
    "JoinGroupResponseMessage",
    "UserJoinedGroupNotificationMessage",
    "LeaveGroupRequestMessage",
    "LeaveGroupResponseMessage",
    "UserLeftGroupNotificationMessage",
    "GetGroupsRequestMessage",
    "GetGroupsResponseMessage",
    "SendGroupChatMessageRequestMessage",
    "SendGroupChatMessageAckMessage",
    "ReceiveGroupChatMessageNotificationMessage",
    "RecallGroupChatMessageRequestMessage",
    "GroupChatMessageRecalledAckMessage",
    "GroupChatMessageRecallNotificationMessage",
    "AddUserToGroupRequestMessage",
    "AddUserToGroupResponseMessage",
    "UserAddedToGroupNotificationMessage",
    "RemoveUserFromGroupRequestMessage",
    "RemoveUserFromGroupResponseMessage",
    "UserRemovedFromGroupNotificationMessage",
    # Error Handling
    "ErrorResponsePayload",
    "ErrorResponseMessage",
]
