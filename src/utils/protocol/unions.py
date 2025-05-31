"""
Protocol Union Types

This module defines the discriminated unions for all message types,
allowing Pydantic to automatically parse JSON into the correct
specific message type based on the 'type' field.
"""

from typing import Union

from pydantic import BaseModel, Field

from .messages import (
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

# Union of all possible message envelopes for parsing
# This allows Pydantic to automatically parse into the correct specific message type
# based on the 'type' field when validating a JSON object or dictionary.
AnyMessage = Union[
    RegisterRequestMessage,
    RegisterResponseMessage,
    LoginRequestMessage,
    LoginResponseMessage,
    LogoutRequestMessage,
    LogoutResponseMessage,
    ErrorResponseMessage,
    HeartbeatRequestMessage,
    HeartbeatResponseMessage,
    UserStatusUpdateNotificationMessage,
    QueryUserStatusRequestMessage,
    QueryUserStatusResponseMessage,
    SendPrivateChatMessageRequestMessage,
    PrivateChatMessageSentAckMessage,
    ReceivePrivateChatMessageNotificationMessage,
]


class MessageWrapper(BaseModel):
    """
    Discriminated union wrapper for all message types.

    This intermediate class helps with parsing JSON into the correct message type
    based on the 'type' field in the message.
    """

    message: AnyMessage = Field(discriminator="type")
