import uuid
from datetime import UTC, datetime
from enum import Enum
from typing import Literal, NewType, Optional

from pydantic import BaseModel, ConfigDict, Field, model_validator

# Type Aliases for IDs and Tokens
UserId = NewType("UserId", str)
GroupId = NewType("GroupId", str)
SessionToken = NewType("SessionToken", str)
SignedPreKeyId = NewType("SignedPreKeyId", int)
OneTimePreKeyId = NewType("OneTimePreKeyId", int)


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
        description="User's Base64 encoded Ed25519 identity public key for E2EE.",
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


class StoredSignedPreKey(BaseModel):
    """
    Represents a user's signed pre-key stored by the server for Signal E2EE.
    """

    model_config = ConfigDict(str_strip_whitespace=True)
    # A user typically has one active SignedPreKey. Old ones might be kept or replaced.
    # Composite unique key (user_id, key_id) should be enforced.

    id: Optional[int] = Field(
        default=None, description="Primary Key, auto-incrementing in the database."
    )
    user_id: UserId = Field(
        description="User ID owning this key. Foreign Key to User.user_id. Should be indexed."
    )
    key_id: SignedPreKeyId = Field(
        description="Client-generated ID for this signed pre-key (unique per user)."
    )
    b64_public_key: str = Field(
        description="Base64 encoded X25519 public key of the SPK."
    )
    signature: str = Field(
        description="Base64 encoded signature of SPK_pub by user's IK_priv."
    )
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))

    @classmethod
    def generate_key_id(cls) -> SignedPreKeyId:
        """Generate a unique key ID."""
        return SignedPreKeyId(uuid.uuid4().int)


class OTPKeyStatus(str, Enum):
    """
    Enum defining one-time pre-key status values.
    """

    ACTIVE = "ACTIVE"
    USED = "USED"


class StoredOneTimePreKey(BaseModel):
    """
    Represents one of a user's one-time pre-keys stored by the server for Signal E2EE.
    These keys are consumed after use.
    """

    model_config = ConfigDict(str_strip_whitespace=True)

    id: Optional[int] = Field(
        default=None, description="Primary Key, auto-incrementing in the database."
    )
    user_id: UserId = Field(
        description="User ID owning this key. Foreign Key to User.user_id. Should be indexed."
    )
    key_id: OneTimePreKeyId = Field(
        description="Client-generated ID for this one-time pre-key (unique per user)."
    )
    b64_public_key: str = Field(
        description="Base64 encoded X25519 public key of the OPK."
    )
    status: OTPKeyStatus = Field(
        default=OTPKeyStatus.ACTIVE,
        description="Status of this OPK.",
    )
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))

    @classmethod
    def generate_key_id(cls) -> OneTimePreKeyId:
        """Generate a unique key ID."""
        return OneTimePreKeyId(uuid.uuid4().int)


class Group(BaseModel):
    """
    Represents a chat group.
    Stores group metadata including name, creator, and creation time.
    """

    model_config = ConfigDict(str_strip_whitespace=True)

    id: Optional[int] = Field(
        default=None, description="Primary Key, auto-incrementing in the database."
    )
    group_id: GroupId = Field(
        description="Server-generated unique group ID. Should be indexed."
    )
    group_name: str = Field(..., max_length=255, description="Name of the group.")
    group_description: Optional[str] = Field(
        default=None, max_length=255, description="Description of the group."
    )
    creator_user_id: UserId = Field(
        description="User ID of the group creator. Foreign Key to User.user_id."
    )
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(UTC),
        description="Timestamp of group creation.",
    )

    @classmethod
    def generate_group_id(cls) -> GroupId:
        """Generate a unique group ID prefixed with 'grp_'."""
        return GroupId(f"grp_{uuid.uuid4().hex[:12]}")


class GroupUserRole(str, Enum):
    """
    Role of a user in a group.
    """

    # TODO: by admin, we mean the user who created the group for now
    ADMIN = "ADMIN"  # The user is an admin of the group
    MEMBER = "MEMBER"  # The user is a member of the group


class GroupMember(BaseModel):
    """
    Represents the membership of a user in a group.
    Links users to groups and stores when they joined.
    """

    model_config = ConfigDict(str_strip_whitespace=True)

    id: Optional[int] = Field(
        default=None, description="Primary Key, auto-incrementing in the database."
    )
    group_id: GroupId = Field(description="Group ID. Foreign Key to Group.group_id.")
    user_id: UserId = Field(
        description="User ID of the member. Foreign Key to User.user_id."
    )
    joined_at: datetime = Field(
        default_factory=lambda: datetime.now(UTC),
        description="Timestamp when the user joined the group.",
    )
    role: GroupUserRole = Field(
        default=GroupUserRole.MEMBER,
        description="Role of the user in the group.",
    )
    # Composite unique key (group_id, user_id) should be enforced by the database.


class RatchetHeader(BaseModel):
    """
    Header information for double ratchet encrypted messages.

    Contains the necessary metadata for maintaining and advancing the ratchet state
    in end-to-end encrypted communications.
    """

    model_config = ConfigDict(extra="forbid")

    sender_ratchet_public_key: str
    message_number_in_chain: int
    previous_message_number_in_chain: int


class MessageContent(BaseModel):
    """
    Represents the content of a message with different encryption types.

    Supports three message types:
    - plaintext: Unencrypted message
    - prekey: Initial encrypted message using Signal protocol
    - ratchet: Subsequent encrypted messages using double ratchet
    """

    model_config = ConfigDict(extra="forbid")

    type: Literal["plaintext", "prekey", "ratchet"]
    body: str = Field(
        ...,
        description="The content of the message. If type is 'plaintext', this is the plaintext message. Otherwise, this is the base64 encoded encrypted message.",
    )

    # Fields specific to prekey messages
    sender_identity_public_key: Optional[str] = None
    sender_ephemeral_public_key: Optional[str] = None
    recipient_signed_pre_key_id: Optional[int] = None
    recipient_one_time_pre_key_id: Optional[int] = None

    # Fields specific to ratchet messages
    ratchet_header: Optional[RatchetHeader] = None

    @model_validator(mode="after")
    def validate_fields_by_type(self):
        """
        Validate that fields are present/absent based on message type.

        Raises:
            ValueError: If required fields are missing or unexpected fields are present
                for the given message type.
        """
        if self.type == "plaintext":
            # Plaintext messages shouldn't have any encryption-specific fields
            if any(
                [
                    self.sender_identity_public_key is not None,
                    self.sender_ephemeral_public_key is not None,
                    self.recipient_signed_pre_key_id is not None,
                    self.recipient_one_time_pre_key_id is not None,
                    self.ratchet_header is not None,
                ]
            ):
                raise ValueError(
                    "Plaintext messages cannot contain prekey or ratchet specific fields"
                )

        elif self.type == "prekey":
            # Prekey messages require specific fields
            if self.sender_identity_public_key is None:
                raise ValueError(
                    "Prekey messages must include sender_identity_public_key"
                )
            if self.sender_ephemeral_public_key is None:
                raise ValueError(
                    "Prekey messages must include sender_ephemeral_public_key"
                )
            if self.recipient_signed_pre_key_id is None:
                raise ValueError(
                    "Prekey messages must include recipient_signed_pre_key_id"
                )

            # Prekey messages shouldn't have ratchet fields
            if self.ratchet_header is not None:
                raise ValueError("Prekey messages cannot contain ratchet_header")

        elif self.type == "ratchet":
            # Ratchet messages require ratchet header
            if self.ratchet_header is None:
                raise ValueError("Ratchet messages must include ratchet_header")

            # Ratchet messages shouldn't have prekey fields
            if any(
                [
                    self.sender_identity_public_key is not None,
                    self.sender_ephemeral_public_key is not None,
                    self.recipient_signed_pre_key_id is not None,
                    self.recipient_one_time_pre_key_id is not None,
                ]
            ):
                raise ValueError(
                    "Ratchet messages cannot contain prekey specific fields"
                )

        return self


class PrivateChatMessageStatus(str, Enum):
    """
    Enum defining private chat message status values.
    """

    ACTIVE = "ACTIVE"
    RECALLED = "RECALLED"


class PrivateChatMessage(BaseModel):
    """
    Represents a private chat message.
    """

    model_config = ConfigDict(extra="forbid")

    id: Optional[int] = Field(
        default=None, description="Primary Key, auto-incrementing in the database."
    )
    message_id: str = Field(
        description="Unique message ID for the private chat message."
    )
    sender_user_id: UserId = Field(
        description="User ID of the sender of the private chat message."
    )
    recipient_user_id: UserId = Field(
        description="User ID of the recipient of the private chat message."
    )
    content: MessageContent = Field(description="Content of the private chat message.")
    status: PrivateChatMessageStatus = Field(
        default=PrivateChatMessageStatus.ACTIVE,
        description="Status of the message (active or recalled).",
    )
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(UTC),
        description="Timestamp of the private chat message creation.",
    )
    recalled_at: Optional[datetime] = Field(
        default=None,
        description="Timestamp when the message was recalled (if applicable).",
    )


class GroupChatMessageStatus(str, Enum):
    """
    Enum defining group chat message status values.
    """

    ACTIVE = "ACTIVE"
    RECALLED = "RECALLED"


class GroupChatMessage(BaseModel):
    """
    Represents a group chat message.
    """

    model_config = ConfigDict(extra="forbid")

    id: Optional[int] = Field(
        default=None, description="Primary Key, auto-incrementing in the database."
    )
    message_id: str = Field(description="Unique message ID for the group chat message.")
    group_id: GroupId = Field(
        description="Group ID where the message was sent. Foreign Key to Group.group_id."
    )
    sender_user_id: UserId = Field(
        description="User ID of the sender of the group chat message."
    )
    content: str = Field(description="Text content of the group chat message.")
    status: GroupChatMessageStatus = Field(
        default=GroupChatMessageStatus.ACTIVE,
        description="Status of the message (active or recalled).",
    )
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(UTC),
        description="Timestamp of the group chat message creation.",
    )
    recalled_at: Optional[datetime] = Field(
        default=None,
        description="Timestamp when the message was recalled (if applicable).",
    )
