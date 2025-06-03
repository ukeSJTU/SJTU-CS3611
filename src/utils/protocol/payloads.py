"""
Protocol Payload Models

This module defines all Pydantic payload models for the chat protocol.
Each payload model represents the data structure for a specific message type,
following the specifications in the protocol documentation.

All models include:
- Type annotations for all fields
- Descriptive docstrings following PEP 257
- Appropriate validation constraints
- ConfigDict with extra="forbid" to prevent additional fields
"""

from datetime import datetime
from typing import List, Optional, Union

from pydantic import BaseModel, ConfigDict, Field, field_serializer, field_validator

from src.common.errors import ErrorCode
from src.common.models import GroupUserRole, MessageContent, UserStatusInfo

# --- Authentication & User Management Payloads ---


class RegisterRequestPayload(BaseModel):
    """
    Payload for user registration requests.

    Includes validation for username and password requirements.
    """

    model_config = ConfigDict(extra="forbid")

    username: str = Field(..., min_length=3, max_length=50)
    password: str = Field(..., min_length=6, max_length=128)
    identity_public_key: Optional[str] = Field(
        default=None,
        description="User's optional Base64 encoded identity public key (e.g., X25519 string).",
    )


class RegisterResponsePayload(BaseModel):
    """
    Payload for registration response.

    Includes success status, message, and user_id if registration was successful.
    """

    model_config = ConfigDict(extra="forbid")

    success: bool
    message: str
    user_id: Optional[str] = None  # UUID as string, present only if successful


class LoginRequestPayload(BaseModel):
    """
    Payload for login requests.

    Contains username and password for authentication only.
    """

    model_config = ConfigDict(extra="forbid")

    username: str
    password: str  # Client sends plain over TLS
    ephemeral_public_key: Optional[str] = Field(
        default=None,
        description="User's optional Base64 encoded ephemeral public key (e.g., X25519 string).",
    )


class LoginResponsePayload(BaseModel):
    """
    Payload for login response.

    Includes authentication result and user details if successful.
    The session token is included in the envelope's token field.
    """

    model_config = ConfigDict(extra="forbid")

    success: bool
    message: str
    user_id: Optional[str] = None  # UUID as string, present only if successful
    username: Optional[str] = None  # Present only if successful
    low_opk_count_warning: Optional[bool] = Field(
        False,
        description="If true, server indicates client's OTPK count is low and should be replenished.",
    )


class LogoutRequestPayload(BaseModel):
    """
    Payload for logout requests.

    This is typically empty as the session token in the envelope is sufficient.
    """

    model_config = ConfigDict(extra="forbid")


class LogoutResponsePayload(BaseModel):
    """
    Payload for logout response.

    Indicates whether the logout was successful.
    """

    model_config = ConfigDict(extra="forbid")

    success: bool
    message: str


# --- Presence & Heartbeat Payloads ---


class HeartbeatRequestPayload(BaseModel):
    """
    Heartbeat request payload sent periodically by clients.

    Used to keep connections alive and synchronize timestamps.
    """

    model_config = ConfigDict(extra="forbid")

    client_timestamp: datetime  # Client's local time


class HeartbeatResponsePayload(BaseModel):
    """
    Server response to a heartbeat request.

    Contains the server's timestamp for clock synchronization.
    """

    model_config = ConfigDict(extra="forbid")

    server_timestamp: datetime  # Server's current time


class UserStatusUpdateNotificationPayload(BaseModel):
    """
    Notification payload for user status changes.

    Sent to clients when a user's online status changes.
    """

    model_config = ConfigDict(extra="forbid")

    content: UserStatusInfo


class QueryUserStatusRequestPayload(BaseModel):
    """
    Request payload to query the online status of multiple users.

    If target_user_ids is empty, returns all currently online users.
    """

    model_config = ConfigDict(extra="forbid")

    target_user_ids: Optional[List[str]] = Field(
        default=[],
        description="List of user_ids. If empty, returns all online users.",
    )


class QueryUserStatusResponsePayload(BaseModel):
    """
    Response payload containing status information for requested users.

    Returns a list of status entries for each requested user ID.
    """

    model_config = ConfigDict(extra="forbid")

    results: List[UserStatusInfo]


# --- Private Chat Payloads ---


class SendPrivateChatMessageRequestPayload(BaseModel):
    """
    Payload for sending a private chat message to another user.

    Supports both plaintext and end-to-end encrypted messages.
    """

    model_config = ConfigDict(extra="forbid")

    recipient_user_id: str
    content: MessageContent
    client_message_id: Optional[str] = None  # UUID as string


class PrivateChatMessageSentAckPayload(BaseModel):
    """
    Acknowledgment payload for private chat message sends.

    The server sends this to confirm successful reception and processing.
    """

    model_config = ConfigDict(extra="forbid")

    status_message: str
    server_message_id: str  # UUID as string
    client_message_id: Optional[str] = None  # UUID as string
    message_timestamp: datetime


class ReceivePrivateChatMessageNotificationPayload(BaseModel):
    """
    Notification payload for an incoming private chat message.

    For E2EE messages, the content field contains the encrypted message.
    """

    model_config = ConfigDict(extra="forbid")

    server_message_id: str  # UUID as string
    sender_user_id: str  # UUID as string
    sender_username: str
    content: MessageContent
    message_timestamp: datetime


class RecallPrivateChatMessageRequestPayload(BaseModel):
    """
    Payload for recalling a private chat message.
    """

    model_config = ConfigDict(extra="forbid")

    recipient_user_id: str
    server_message_id_to_recall: str
    client_recall_request_id: Optional[str] = None


class PrivateChatMessageRecallAckPayload(BaseModel):
    """
    Payload for recalling a private chat message.
    """

    model_config = ConfigDict(extra="forbid")

    status: bool
    status_message: str
    recalled_server_message_id: str
    client_recall_request_id: str


class ReceivePrivateChatMessageRecallNotificationPayload(BaseModel):
    """
    Payload for receiving a private chat message recall notification.
    """

    model_config = ConfigDict(extra="forbid")

    server_message_id_to_recall: str
    recalled_by_user_id: str
    chat_partner_user_id: str
    recall_timestamp: datetime


# --- Group Chat Payloads ---


class CreateGroupRequestPayload(BaseModel):
    """
    Payload for creating a new group chat.

    Contains the group name and optional description.
    """

    model_config = ConfigDict(extra="forbid")

    group_name: str = Field(..., min_length=1, max_length=100)
    group_description: Optional[str] = Field(default=None, max_length=500)


class CreateGroupResponsePayload(BaseModel):
    """
    Response payload for group creation requests.

    Includes success status, message, and group details if successful.
    """

    model_config = ConfigDict(extra="forbid")

    success: bool
    message: str
    group_id: Optional[str] = None
    group_name: Optional[str] = None
    group_description: Optional[str] = None


class UpdateGroupInfoRequestPayload(BaseModel):
    """
    Payload for updating group information.

    Contains the group ID and new values for name and/or description.
    """

    model_config = ConfigDict(extra="forbid")

    group_id: str
    group_name: Optional[str] = Field(default=None, min_length=1, max_length=100)
    group_description: Optional[str] = Field(default=None, max_length=500)


class UpdateGroupInfoResponsePayload(BaseModel):
    """
    Response payload for group information update requests.

    Includes success status, message, and updated group details if successful.
    """

    model_config = ConfigDict(extra="forbid")

    success: bool
    message: str
    group_id: Optional[str] = None
    group_name: Optional[str] = None
    group_description: Optional[str] = None


class GroupInfoUpdatedNotificationPayload(BaseModel):
    """
    Notification payload for group information updates.

    Sent to all group members when group details are changed.
    """

    model_config = ConfigDict(extra="forbid")

    group_id: str
    updated_by_user_id: str
    updated_by_username: str
    new_group_name: Optional[str] = None
    new_group_description: Optional[str] = None


class JoinGroupRequestPayload(BaseModel):
    """
    Payload for group join requests.

    Contains the ID of the group to join.
    """

    model_config = ConfigDict(extra="forbid")

    group_id: str


class JoinGroupResponsePayload(BaseModel):
    """
    Response payload for group join requests.

    Includes success status, message, and group details if successful.
    """

    model_config = ConfigDict(extra="forbid")

    success: bool
    message: str
    group_id: Optional[str] = None
    group_name: Optional[str] = None


class UserJoinedGroupNotificationPayload(BaseModel):
    """
    Notification payload for user join events.

    Sent to group members when a new user joins the group.
    """

    model_config = ConfigDict(extra="forbid")

    group_id: str
    joined_user_id: str
    joined_username: str


class LeaveGroupRequestPayload(BaseModel):
    """
    Payload for group leave requests.

    Contains the ID of the group to leave.
    """

    model_config = ConfigDict(extra="forbid")

    group_id: str


class LeaveGroupResponsePayload(BaseModel):
    """
    Response payload for group leave requests.

    Includes success status, message, and group ID if successful.
    """

    model_config = ConfigDict(extra="forbid")

    success: bool
    message: str
    group_id: Optional[str] = None


class UserLeftGroupNotificationPayload(BaseModel):
    """
    Notification payload for user leave events.

    Sent to group members when a user leaves the group.
    """

    model_config = ConfigDict(extra="forbid")

    group_id: str
    left_user_id: str
    left_username: str


class GetGroupsRequestPayload(BaseModel):
    """
    Payload for requesting group lists.

    If user_id is provided, returns that user's groups.
    If get_all is true, returns all groups on the server.
    If neither is provided, returns the current user's groups.
    """

    model_config = ConfigDict(extra="forbid")

    user_id: Optional[str] = None
    get_all: Optional[bool] = None


class GroupInfo(BaseModel):
    """
    Information about a group in the group list.
    """

    group_id: str
    group_name: str
    group_description: Optional[str] = None
    last_message_snippet: Optional[str] = None
    unread_count: Optional[int] = None
    user_role: Optional[GroupUserRole] = (
        None  # If None, the user is not a member of the group
    )


class GetGroupsResponsePayload(BaseModel):
    """
    Response payload for group list requests.

    Contains a list of groups based on the request parameters.
    """

    model_config = ConfigDict(extra="forbid")

    success: bool
    groups: List[GroupInfo] = []


class SendGroupChatMessageRequestPayload(BaseModel):
    """
    Payload for sending a group chat message.

    Contains group ID, message content, and client-generated message ID.
    """

    model_config = ConfigDict(extra="forbid")

    group_id: str
    content: str
    client_message_id: str


class SendGroupChatMessageAckPayload(BaseModel):
    """
    Acknowledgment payload for group chat message sends.

    Server sends this to confirm successful reception and processing.
    """

    model_config = ConfigDict(extra="forbid")

    status_message: str
    server_message_id: str
    client_message_id: str
    message_server_timestamp: datetime


class ReceiveGroupChatMessageNotificationPayload(BaseModel):
    """
    Notification payload for incoming group chat messages.

    Contains message details including sender information, content, and timestamp.
    """

    model_config = ConfigDict(extra="forbid")

    group_id: str
    server_message_id: str
    sender_user_id: str
    sender_username: str
    content: str
    message_timestamp: datetime


class RecallGroupChatMessageRequestPayload(BaseModel):
    """
    Payload for recalling a group chat message.

    Contains group ID, message ID to recall, and optional client-generated request ID.
    """

    model_config = ConfigDict(extra="forbid")

    group_id: str
    server_message_id_to_recall: str
    client_recall_request_id: Optional[str] = None


class GroupChatMessageRecalledAckPayload(BaseModel):
    """
    Acknowledgment payload for group chat message recall requests.

    Contains status information and details about the recalled message.
    """

    model_config = ConfigDict(extra="forbid")

    status_code: int
    status_message: str
    recalled_server_message_id: str
    client_recall_request_id: Optional[str] = None


class GroupChatMessageRecallNotificationPayload(BaseModel):
    """
    Notification payload for group chat message recalls.

    Sent to group members when a message is recalled.
    """

    model_config = ConfigDict(extra="forbid")

    group_id: str
    recalled_server_message_id: str
    recalled_by_user_id: str
    recall_timestamp: datetime


class AddUserToGroupRequestPayload(BaseModel):
    """
    Payload for adding a user to a group.

    Contains the group ID and the user ID to add.
    """

    model_config = ConfigDict(extra="forbid")

    group_id: str
    user_id: str


class AddUserToGroupResponsePayload(BaseModel):
    """
    Response payload for add user to group requests.

    Includes success status, message, and IDs of the group and added user.
    """

    model_config = ConfigDict(extra="forbid")

    success: bool
    message: str
    group_id: str
    user_id: str


class UserAddedToGroupNotificationPayload(BaseModel):
    """
    Notification payload for user added to group events.

    Sent to group members when a user is added to the group by another user.
    """

    model_config = ConfigDict(extra="forbid")

    group_id: str
    group_name: str
    added_user_id: str
    added_username: str
    added_by_user_id: str
    added_by_username: str


class RemoveUserFromGroupRequestPayload(BaseModel):
    """
    Payload for removing a user from a group.

    Contains the group ID, the user ID to remove, and an optional reason.
    """

    model_config = ConfigDict(extra="forbid")

    group_id: str
    user_id: str
    reason: Optional[str] = None


class RemoveUserFromGroupResponsePayload(BaseModel):
    """
    Response payload for remove user from group requests.

    Includes success status, message, and IDs of the group and removed user.
    """

    model_config = ConfigDict(extra="forbid")

    success: bool
    message: str
    group_id: str
    user_id: str


class UserRemovedFromGroupNotificationPayload(BaseModel):
    """
    Notification payload for user removed from group events.

    Sent to group members when a user is removed from the group by another user.
    """

    model_config = ConfigDict(extra="forbid")

    group_id: str
    group_name: str
    removed_user_id: str
    removed_username: str
    removed_by_user_id: str
    removed_by_username: str
    reason: Optional[str] = None


# --- Error Response Payload ---


class ErrorResponsePayload(BaseModel):
    """
    General error response payload.

    Used when a request cannot be processed due to an error.
    """

    model_config = ConfigDict(extra="forbid")

    error_code: ErrorCode
    error_message: str
    error_details: Optional[dict] = None
    retry_after: Optional[int] = None  # Seconds to wait before retry
    request_id: Optional[str] = None  # Server internal request tracking ID

    @field_validator("error_code", mode="before")
    @classmethod
    def validate_error_code(cls, v: Union[ErrorCode, int]) -> ErrorCode:
        """
        Validate and convert error_code field.

        - If input is ErrorCode enum, return it directly
        - If input is integer, try to convert to corresponding ErrorCode enum value
        - If no matching enum found, return UNKNOWN_ERROR (for backward compatibility)
        """
        if isinstance(v, ErrorCode):
            return v

        if isinstance(v, int):
            # Try to find matching ErrorCode enum value
            for error_code in ErrorCode:
                if error_code.value == v:
                    return error_code

        # If not ErrorCode or int or no matching enum found, let Pydantic handle type error
        return v  # type: ignore

    @field_serializer("error_code")
    def serialize_error_code(self, value: ErrorCode) -> int:
        """Serialize ErrorCode to integer"""
        return value.value
