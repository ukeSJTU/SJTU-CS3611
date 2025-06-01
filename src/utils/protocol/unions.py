"""
Protocol Union Types

This module defines the discriminated unions for all message types,
allowing Pydantic to automatically parse JSON into the correct
specific message type based on the 'type' field.
"""

from typing import Union

from pydantic import BaseModel, Field

from .messages import (
    CreateGroupRequestMessage,
    CreateGroupResponseMessage,
    ErrorResponseMessage,
    GetMyGroupsRequestMessage,
    GetMyGroupsResponseMessage,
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
    SendGroupChatMessageAckMessage,
    SendGroupChatMessageRequestMessage,
    SendPrivateChatMessageRequestMessage,
    UpdateGroupInfoRequestMessage,
    UpdateGroupInfoResponseMessage,
    UserJoinedGroupNotificationMessage,
    UserLeftGroupNotificationMessage,
    UserStatusUpdateNotificationMessage,
)

# Union of all possible message envelopes for parsing
# This allows Pydantic to automatically parse into the correct specific message type
# based on the 'type' field when validating a JSON object or dictionary.
AnyMessage = Union[
    # Authentication & User Management
    RegisterRequestMessage,
    RegisterResponseMessage,
    LoginRequestMessage,
    LoginResponseMessage,
    LogoutRequestMessage,
    LogoutResponseMessage,
    # Error handling
    ErrorResponseMessage,
    # Presence & Heartbeat
    HeartbeatRequestMessage,
    HeartbeatResponseMessage,
    UserStatusUpdateNotificationMessage,
    QueryUserStatusRequestMessage,
    QueryUserStatusResponseMessage,
    # Private Chat
    SendPrivateChatMessageRequestMessage,
    PrivateChatMessageSentAckMessage,
    ReceivePrivateChatMessageNotificationMessage,
    RecallPrivateChatMessageRequestMessage,
    PrivateChatMessageRecallAckMessage,
    ReceivePrivateChatMessageRecallNotificationMessage,
    # Group Chat
    CreateGroupRequestMessage,
    CreateGroupResponseMessage,
    UpdateGroupInfoRequestMessage,
    UpdateGroupInfoResponseMessage,
    GroupInfoUpdatedNotificationMessage,
    JoinGroupRequestMessage,
    JoinGroupResponseMessage,
    UserJoinedGroupNotificationMessage,
    LeaveGroupRequestMessage,
    LeaveGroupResponseMessage,
    UserLeftGroupNotificationMessage,
    GetMyGroupsRequestMessage,
    GetMyGroupsResponseMessage,
    SendGroupChatMessageRequestMessage,
    SendGroupChatMessageAckMessage,
    ReceiveGroupChatMessageNotificationMessage,
    RecallGroupChatMessageRequestMessage,
    GroupChatMessageRecalledAckMessage,
    GroupChatMessageRecallNotificationMessage,
]


class MessageWrapper(BaseModel):
    """
    Discriminated union wrapper for all message types.

    This intermediate class helps with parsing JSON into the correct message type
    based on the 'type' field in the message.
    """

    message: AnyMessage = Field(discriminator="type")
