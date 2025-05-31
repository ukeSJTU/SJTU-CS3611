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
from src.common.models import MessageContent, UserStatusInfo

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
