import uuid
from datetime import UTC, datetime
from enum import Enum
from typing import NewType, Optional

from pydantic import BaseModel, ConfigDict, Field

# Type Aliases for IDs and Tokens
UserId = NewType("UserId", str)
SessionToken = NewType("SessionToken", str)


class UserStatus(str, Enum):
    """
    Enum defining user online status values.

    These values are used in presence management and user status queries.
    """

    ONLINE = "ONLINE"
    OFFLINE = "OFFLINE"
    UNKNOWN = "UNKNOWN"  # Used for users not found in database
    # TODO: below statuses are not used yet
    AWAY = "AWAY"
    BUSY = "BUSY"
    INVISIBLE = "INVISIBLE"
    PENDING = "PENDING"
    BANNED = "BANNED"


class UserStatusInfo(BaseModel):
    """
    Represents a user's status information.
    """

    user_id: UserId
    username: str
    status: UserStatus
    last_seen: Optional[datetime] = None

    def __str__(self) -> str:
        return f"UserStatusInfo(user_id={self.user_id}, username={self.username}, status={self.status}, last_seen={self.last_seen})"

    def __repr__(self) -> str:
        return self.__str__()


class User(BaseModel):
    """
    Represents a user in the chat system.
    Stores user credentials, identity information, and timestamps.
    """

    model_config = ConfigDict(str_strip_whitespace=True)

    id: Optional[int] = Field(
        default=None, description="Primary Key, auto-incrementing in the database."
    )
    user_id: UserId = Field(
        description="Server-generated unique user ID (e.g., 'usr_sj20djn2'). Should be indexed."
    )
    username: str = Field(
        max_length=255, description="Unique username for the user. Should be indexed."
    )
    hashed_password: str = Field(description="Hashed password for secure storage.")
    b64_identity_public_key: Optional[str] = Field(
        default=None,
        description="User's Base64 encoded X25519 identity public key for E2EE.",
    )

    created_at: datetime = Field(
        default_factory=lambda: datetime.now(UTC),
        description="Timestamp of user creation.",
    )
    last_login_at: Optional[datetime] = Field(
        default=None, description="Timestamp of the user's last login."
    )

    @classmethod
    def generate_user_id(cls) -> UserId:
        """Generate a unique user ID prefixed with 'usr_'."""
        return UserId(f"usr_{uuid.uuid4().hex[:12]}")


class UserSession(BaseModel):
    """
    Represents an authenticated user session on the server.
    Stores session token, user association, and E2EE ephemeral key.
    """

    model_config = ConfigDict(str_strip_whitespace=True)

    id: Optional[int] = Field(
        default=None, description="Primary Key, auto-incrementing in the database."
    )
    token: SessionToken = Field(
        description="Server-generated unique session token. Should be indexed."
    )
    user_id: UserId = Field(
        description="User ID associated with this session. Foreign Key to User.user_id."
    )
    b64_ephemeral_public_key: Optional[str] = Field(
        default=None,
        description="User's current Base64 encoded X25519 ephemeral public key for this session.",
    )
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(UTC),
        description="Timestamp of session creation.",
    )
    expires_at: datetime = Field(description="Timestamp when the session expires.")

    @classmethod
    def generate_token(cls) -> SessionToken:
        """Generate a unique session token."""
        return SessionToken(uuid.uuid4().hex)
