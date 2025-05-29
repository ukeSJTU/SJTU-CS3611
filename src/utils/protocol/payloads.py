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

from typing import Optional

from pydantic import BaseModel, ConfigDict, Field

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


# --- Error Response Payload ---


class ErrorResponsePayload(BaseModel):
    """
    General error response payload.

    Used when a request cannot be processed due to an error.
    """

    model_config = ConfigDict(extra="forbid")

    error_code: int
    error_message: str
    error_details: Optional[dict] = None
    retry_after: Optional[int] = None  # Seconds to wait before retry
    request_id: Optional[str] = None  # Server internal request tracking ID
