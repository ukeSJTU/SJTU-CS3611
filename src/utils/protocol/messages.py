"""
Protocol Message Envelope Models

This module defines the message envelope models that wrap payload data
with common metadata fields like message_id, timestamp, token, etc.

All messages inherit from BaseMessageEnvelope and use Literal types
for the discriminated union pattern that allows automatic parsing
based on the 'type' field.
"""

import uuid
from datetime import UTC, datetime
from typing import Any, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_serializer, field_validator

from .enums import MessageType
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


class BaseMessageEnvelope(BaseModel):
    """
    Base envelope class for all messages in the protocol.

    This class provides common fields for all messages:
    - message_id: Unique identifier for the message
    - type: Message type (discriminator field for parsing)
    - timestamp: When the message was created (in UTC)
    - token: Optional authentication token for authenticated requests
    - correlation_id: Optional ID to correlate requests with responses

    All specific message types inherit from this class and add their
    specific payload field.
    """

    model_config = ConfigDict(extra="forbid")

    message_id: uuid.UUID = Field(default_factory=uuid.uuid4)
    type: MessageType  # Discriminator field
    timestamp: datetime = Field(default_factory=lambda: datetime.now(UTC))
    token: Optional[str] = None  # Authentication token
    correlation_id: Optional[uuid.UUID] = None  # For request-response correlation
    payload: Any  # Will be overridden by specific message types

    @field_serializer("message_id", "correlation_id")
    def serialize_uuid(self, value: Optional[uuid.UUID]) -> Optional[str]:
        """Serialize UUID field to string"""
        return str(value) if value is not None else None

    @field_serializer("timestamp")
    def serialize_timestamp(self, value: datetime) -> str:
        """Serialize datetime to ISO format string"""
        return value.isoformat()

    @field_validator("timestamp", mode="before")
    @classmethod
    def ensure_utc_timestamp(cls, value: Any) -> datetime:
        """
        Ensures that all timestamps are properly converted to UTC.

        Handles:
        - ISO 8601 string timestamps (with or without 'Z' suffix)
        - datetime objects (with or without timezone)

        Args:
            value: The timestamp value to validate/convert

        Returns:
            A datetime object in UTC timezone

        Raises:
            ValueError: If the timestamp format is invalid
        """
        if isinstance(value, str):
            try:
                # Handle 'Z' for UTC explicitly for wider compatibility
                if value.endswith("Z"):
                    dt = datetime.fromisoformat(value[:-1] + "+00:00")
                else:
                    dt = datetime.fromisoformat(value)
            except ValueError:
                raise ValueError("Invalid ISO 8601 timestamp format")

            if dt.tzinfo is None:
                return dt.replace(tzinfo=UTC)
            return dt.astimezone(UTC)
        if isinstance(value, datetime):
            if value.tzinfo is None:
                return value.replace(tzinfo=UTC)
            return value.astimezone(UTC)
        # If it's already a datetime object from default_factory, it should be fine
        if not isinstance(value, datetime):  # Should not happen with default_factory
            raise ValueError("Timestamp must be a datetime object or ISO 8601 string")
        return value


# --- Authentication & User Management Messages ---


class RegisterRequestMessage(BaseMessageEnvelope):
    """Message envelope for registration requests."""

    type: Literal[MessageType.REGISTER_REQUEST] = MessageType.REGISTER_REQUEST
    payload: RegisterRequestPayload


class RegisterResponseMessage(BaseMessageEnvelope):
    """Message envelope for registration responses."""

    type: Literal[MessageType.REGISTER_RESPONSE] = MessageType.REGISTER_RESPONSE
    payload: RegisterResponsePayload


class LoginRequestMessage(BaseMessageEnvelope):
    """Message envelope for login requests."""

    type: Literal[MessageType.LOGIN_REQUEST] = MessageType.LOGIN_REQUEST
    payload: LoginRequestPayload


class LoginResponseMessage(BaseMessageEnvelope):
    """
    Message envelope for login responses.

    Note: The session token is set in the BaseMessageEnvelope.token field.
    """

    type: Literal[MessageType.LOGIN_RESPONSE] = MessageType.LOGIN_RESPONSE
    payload: LoginResponsePayload


class LogoutRequestMessage(BaseMessageEnvelope):
    """Message envelope for logout requests."""

    type: Literal[MessageType.LOGOUT_REQUEST] = MessageType.LOGOUT_REQUEST
    payload: LogoutRequestPayload


class LogoutResponseMessage(BaseMessageEnvelope):
    """Message envelope for logout responses."""

    type: Literal[MessageType.LOGOUT_RESPONSE] = MessageType.LOGOUT_RESPONSE
    payload: LogoutResponsePayload


# --- Presence & Heartbeat Messages ---


class HeartbeatRequestMessage(BaseMessageEnvelope):
    """Message envelope for heartbeat requests."""

    type: Literal[MessageType.HEARTBEAT_REQUEST] = MessageType.HEARTBEAT_REQUEST
    payload: HeartbeatRequestPayload


class HeartbeatResponseMessage(BaseMessageEnvelope):
    """Message envelope for heartbeat responses."""

    type: Literal[MessageType.HEARTBEAT_RESPONSE] = MessageType.HEARTBEAT_RESPONSE
    payload: HeartbeatResponsePayload


class UserStatusUpdateNotificationMessage(BaseMessageEnvelope):
    """Message envelope for user status update notifications."""

    type: Literal[MessageType.USER_STATUS_UPDATE_NOTIFICATION] = (
        MessageType.USER_STATUS_UPDATE_NOTIFICATION
    )
    payload: UserStatusUpdateNotificationPayload


class QueryUserStatusRequestMessage(BaseMessageEnvelope):
    """Message envelope for user status query requests."""

    type: Literal[MessageType.QUERY_USER_STATUS_REQUEST] = (
        MessageType.QUERY_USER_STATUS_REQUEST
    )
    payload: QueryUserStatusRequestPayload


class QueryUserStatusResponseMessage(BaseMessageEnvelope):
    """Message envelope for user status query responses."""

    type: Literal[MessageType.QUERY_USER_STATUS_RESPONSE] = (
        MessageType.QUERY_USER_STATUS_RESPONSE
    )
    payload: QueryUserStatusResponsePayload


# --- Private Chat Messages ---


class SendPrivateChatMessageRequestMessage(BaseMessageEnvelope):
    """Message envelope for send private chat message requests."""

    type: Literal[MessageType.SEND_PRIVATE_CHAT_MESSAGE_REQUEST] = (
        MessageType.SEND_PRIVATE_CHAT_MESSAGE_REQUEST
    )
    payload: SendPrivateChatMessageRequestPayload


class PrivateChatMessageSentAckMessage(BaseMessageEnvelope):
    """Message envelope for private chat message sent acknowledgments."""

    type: Literal[MessageType.PRIVATE_CHAT_MESSAGE_SENT_ACK] = (
        MessageType.PRIVATE_CHAT_MESSAGE_SENT_ACK
    )
    payload: PrivateChatMessageSentAckPayload


class ReceivePrivateChatMessageNotificationMessage(BaseMessageEnvelope):
    """Message envelope for receive private chat message notifications."""

    type: Literal[MessageType.RECEIVE_PRIVATE_CHAT_MESSAGE_NOTIFICATION] = (
        MessageType.RECEIVE_PRIVATE_CHAT_MESSAGE_NOTIFICATION
    )
    payload: ReceivePrivateChatMessageNotificationPayload


class RecallPrivateChatMessageRequestMessage(BaseMessageEnvelope):
    """Message envelope for recall private chat message requests."""

    type: Literal[MessageType.RECALL_PRIVATE_CHAT_MESSAGE_REQUEST] = (
        MessageType.RECALL_PRIVATE_CHAT_MESSAGE_REQUEST
    )
    payload: RecallPrivateChatMessageRequestPayload


class PrivateChatMessageRecallAckMessage(BaseMessageEnvelope):
    """Message envelope for private chat message recall acknowledgments."""

    type: Literal[MessageType.PRIVATE_CHAT_MESSAGE_RECALLED_ACK] = (
        MessageType.PRIVATE_CHAT_MESSAGE_RECALLED_ACK
    )
    payload: PrivateChatMessageRecallAckPayload


class ReceivePrivateChatMessageRecallNotificationMessage(BaseMessageEnvelope):
    """Message envelope for receive private chat message recall notifications."""

    type: Literal[MessageType.RECEIVE_PRIVATE_CHAT_MESSAGE_RECALL_NOTIFICATION] = (
        MessageType.RECEIVE_PRIVATE_CHAT_MESSAGE_RECALL_NOTIFICATION
    )
    payload: ReceivePrivateChatMessageRecallNotificationPayload


# --- Error Response Message ---


class ErrorResponseMessage(BaseMessageEnvelope):
    """Message envelope for error responses."""

    type: Literal[MessageType.ERROR_RESPONSE] = MessageType.ERROR_RESPONSE
    payload: ErrorResponsePayload


# --- Group Chat Messages ---


class CreateGroupRequestMessage(BaseMessageEnvelope):
    """Message envelope for group creation requests."""

    type: Literal[MessageType.CREATE_GROUP_REQUEST] = MessageType.CREATE_GROUP_REQUEST
    payload: CreateGroupRequestPayload


class CreateGroupResponseMessage(BaseMessageEnvelope):
    """Message envelope for group creation responses."""

    type: Literal[MessageType.CREATE_GROUP_RESPONSE] = MessageType.CREATE_GROUP_RESPONSE
    payload: CreateGroupResponsePayload


class UpdateGroupInfoRequestMessage(BaseMessageEnvelope):
    """Message envelope for group info update requests."""

    type: Literal[MessageType.UPDATE_GROUP_INFO_REQUEST] = (
        MessageType.UPDATE_GROUP_INFO_REQUEST
    )
    payload: UpdateGroupInfoRequestPayload


class UpdateGroupInfoResponseMessage(BaseMessageEnvelope):
    """Message envelope for group info update responses."""

    type: Literal[MessageType.UPDATE_GROUP_INFO_RESPONSE] = (
        MessageType.UPDATE_GROUP_INFO_RESPONSE
    )
    payload: UpdateGroupInfoResponsePayload


class GroupInfoUpdatedNotificationMessage(BaseMessageEnvelope):
    """Message envelope for group info update notifications."""

    type: Literal[MessageType.GROUP_INFO_UPDATED_NOTIFICATION] = (
        MessageType.GROUP_INFO_UPDATED_NOTIFICATION
    )
    payload: GroupInfoUpdatedNotificationPayload


class JoinGroupRequestMessage(BaseMessageEnvelope):
    """Message envelope for group join requests."""

    type: Literal[MessageType.JOIN_GROUP_REQUEST] = MessageType.JOIN_GROUP_REQUEST
    payload: JoinGroupRequestPayload


class JoinGroupResponseMessage(BaseMessageEnvelope):
    """Message envelope for group join responses."""

    type: Literal[MessageType.JOIN_GROUP_RESPONSE] = MessageType.JOIN_GROUP_RESPONSE
    payload: JoinGroupResponsePayload


class UserJoinedGroupNotificationMessage(BaseMessageEnvelope):
    """Message envelope for user joined group notifications."""

    type: Literal[MessageType.USER_JOINED_GROUP_NOTIFICATION] = (
        MessageType.USER_JOINED_GROUP_NOTIFICATION
    )
    payload: UserJoinedGroupNotificationPayload


class LeaveGroupRequestMessage(BaseMessageEnvelope):
    """Message envelope for group leave requests."""

    type: Literal[MessageType.LEAVE_GROUP_REQUEST] = MessageType.LEAVE_GROUP_REQUEST
    payload: LeaveGroupRequestPayload


class LeaveGroupResponseMessage(BaseMessageEnvelope):
    """Message envelope for group leave responses."""

    type: Literal[MessageType.LEAVE_GROUP_RESPONSE] = MessageType.LEAVE_GROUP_RESPONSE
    payload: LeaveGroupResponsePayload


class UserLeftGroupNotificationMessage(BaseMessageEnvelope):
    """Message envelope for user left group notifications."""

    type: Literal[MessageType.USER_LEFT_GROUP_NOTIFICATION] = (
        MessageType.USER_LEFT_GROUP_NOTIFICATION
    )
    payload: UserLeftGroupNotificationPayload


class GetGroupsRequestMessage(BaseMessageEnvelope):
    """Message envelope for getting group list requests."""

    type: Literal[MessageType.GET_GROUPS_REQUEST] = MessageType.GET_GROUPS_REQUEST
    payload: GetGroupsRequestPayload


class GetGroupsResponseMessage(BaseMessageEnvelope):
    """Message envelope for getting group list responses."""

    type: Literal[MessageType.GET_GROUPS_RESPONSE] = MessageType.GET_GROUPS_RESPONSE
    payload: GetGroupsResponsePayload


class SendGroupChatMessageRequestMessage(BaseMessageEnvelope):
    """Message envelope for send group chat message requests."""

    type: Literal[MessageType.SEND_GROUP_CHAT_MESSAGE_REQUEST] = (
        MessageType.SEND_GROUP_CHAT_MESSAGE_REQUEST
    )
    payload: SendGroupChatMessageRequestPayload


class SendGroupChatMessageAckMessage(BaseMessageEnvelope):
    """Message envelope for group chat message sent acknowledgments."""

    type: Literal[MessageType.SEND_GROUP_CHAT_MESSAGE_ACK] = (
        MessageType.SEND_GROUP_CHAT_MESSAGE_ACK
    )
    payload: SendGroupChatMessageAckPayload


class ReceiveGroupChatMessageNotificationMessage(BaseMessageEnvelope):
    """Message envelope for receive group chat message notifications."""

    type: Literal[MessageType.RECEIVE_GROUP_CHAT_MESSAGE_NOTIFICATION] = (
        MessageType.RECEIVE_GROUP_CHAT_MESSAGE_NOTIFICATION
    )
    payload: ReceiveGroupChatMessageNotificationPayload


class RecallGroupChatMessageRequestMessage(BaseMessageEnvelope):
    """Message envelope for recall group chat message requests."""

    type: Literal[MessageType.RECALL_GROUP_CHAT_MESSAGE_REQUEST] = (
        MessageType.RECALL_GROUP_CHAT_MESSAGE_REQUEST
    )
    payload: RecallGroupChatMessageRequestPayload


class GroupChatMessageRecalledAckMessage(BaseMessageEnvelope):
    """Message envelope for group chat message recall acknowledgments."""

    type: Literal[MessageType.GROUP_CHAT_MESSAGE_RECALLED_ACK] = (
        MessageType.GROUP_CHAT_MESSAGE_RECALLED_ACK
    )
    payload: GroupChatMessageRecalledAckPayload


class GroupChatMessageRecallNotificationMessage(BaseMessageEnvelope):
    """Message envelope for group chat message recall notifications."""

    type: Literal[MessageType.GROUP_CHAT_MESSAGE_RECALL_NOTIFICATION] = (
        MessageType.GROUP_CHAT_MESSAGE_RECALL_NOTIFICATION
    )
    payload: GroupChatMessageRecallNotificationPayload


class AddUserToGroupRequestMessage(BaseMessageEnvelope):
    """Message envelope for add user to group requests."""

    type: Literal[MessageType.ADD_USER_TO_GROUP_REQUEST] = (
        MessageType.ADD_USER_TO_GROUP_REQUEST
    )
    payload: AddUserToGroupRequestPayload


class AddUserToGroupResponseMessage(BaseMessageEnvelope):
    """Message envelope for add user to group responses."""

    type: Literal[MessageType.ADD_USER_TO_GROUP_RESPONSE] = (
        MessageType.ADD_USER_TO_GROUP_RESPONSE
    )
    payload: AddUserToGroupResponsePayload


class UserAddedToGroupNotificationMessage(BaseMessageEnvelope):
    """Message envelope for user added to group notifications."""

    type: Literal[MessageType.USER_ADDED_TO_GROUP_NOTIFICATION] = (
        MessageType.USER_ADDED_TO_GROUP_NOTIFICATION
    )
    payload: UserAddedToGroupNotificationPayload


class RemoveUserFromGroupRequestMessage(BaseMessageEnvelope):
    """Message envelope for remove user from group requests."""

    type: Literal[MessageType.REMOVE_USER_FROM_GROUP_REQUEST] = (
        MessageType.REMOVE_USER_FROM_GROUP_REQUEST
    )
    payload: RemoveUserFromGroupRequestPayload


class RemoveUserFromGroupResponseMessage(BaseMessageEnvelope):
    """Message envelope for remove user from group responses."""

    type: Literal[MessageType.REMOVE_USER_FROM_GROUP_RESPONSE] = (
        MessageType.REMOVE_USER_FROM_GROUP_RESPONSE
    )
    payload: RemoveUserFromGroupResponsePayload


class UserRemovedFromGroupNotificationMessage(BaseMessageEnvelope):
    """Message envelope for user removed from group notifications."""

    type: Literal[MessageType.USER_REMOVED_FROM_GROUP_NOTIFICATION] = (
        MessageType.USER_REMOVED_FROM_GROUP_NOTIFICATION
    )
    payload: UserRemovedFromGroupNotificationPayload
