"""
Handler modules for the chat server.

This package contains all message handlers organized by functional category.
Each handler module contains specific handlers for related message types.
"""

from typing import Any, Awaitable, Callable, Dict, Protocol, TypeVar

from pydantic import BaseModel

from src.utils.protocol.enums import MessageType

# Import all handler functions from their respective modules
from .auth_handlers import (
    handle_login_request,
    handle_logout_request,
    handle_register_request,
)
from .base import HandlerContext
from .group_chat import (
    handle_add_user_to_group_request,
    handle_create_group_request,
    handle_get_groups_request,
    handle_join_group_request,
    handle_leave_group_request,
    handle_recall_group_chat_message_request,
    handle_remove_user_from_group_request,
    handle_send_group_chat_message_request,
    handle_update_group_info_request,
)
from .presence_handlers import (
    handle_heartbeat_request,
    handle_query_user_status_request,
)
from .private_chat import (
    handle_recall_private_chat_message_request,
    handle_send_private_chat_message_request,
)

# Define a TypeVar for BaseModel subclasses with contravariance
PayloadT = TypeVar("PayloadT", bound=BaseModel, contravariant=True)


# Define a protocol for message handlers
class MessageHandler(Protocol[PayloadT]):
    """Protocol for message handler functions."""

    async def __call__(self, payload: PayloadT, context: HandlerContext) -> None:
        """Handle a message with given payload and context."""
        ...


# Define the mapping of message types to handler functions
MESSAGE_HANDLER_MAP: Dict[
    MessageType, Callable[[Any, HandlerContext], Awaitable[None]]
] = {
    # User Authentication
    MessageType.REGISTER_REQUEST: handle_register_request,
    MessageType.LOGIN_REQUEST: handle_login_request,
    MessageType.LOGOUT_REQUEST: handle_logout_request,
    # Presence
    MessageType.HEARTBEAT_REQUEST: handle_heartbeat_request,
    MessageType.QUERY_USER_STATUS_REQUEST: handle_query_user_status_request,
    # Private Chat
    MessageType.SEND_PRIVATE_CHAT_MESSAGE_REQUEST: handle_send_private_chat_message_request,
    MessageType.RECALL_PRIVATE_CHAT_MESSAGE_REQUEST: handle_recall_private_chat_message_request,
    # Group Chat
    MessageType.CREATE_GROUP_REQUEST: handle_create_group_request,
    MessageType.UPDATE_GROUP_INFO_REQUEST: handle_update_group_info_request,
    MessageType.JOIN_GROUP_REQUEST: handle_join_group_request,
    MessageType.LEAVE_GROUP_REQUEST: handle_leave_group_request,
    MessageType.GET_GROUPS_REQUEST: handle_get_groups_request,
    MessageType.SEND_GROUP_CHAT_MESSAGE_REQUEST: handle_send_group_chat_message_request,
    MessageType.RECALL_GROUP_CHAT_MESSAGE_REQUEST: handle_recall_group_chat_message_request,
    MessageType.ADD_USER_TO_GROUP_REQUEST: handle_add_user_to_group_request,
    MessageType.REMOVE_USER_FROM_GROUP_REQUEST: handle_remove_user_from_group_request,
}

# Export all handlers and context for external use
__all__ = [
    # Base context and protocols
    "HandlerContext",
    "MessageHandler",
    "MESSAGE_HANDLER_MAP",
    # Authentication handlers
    "handle_register_request",
    "handle_login_request",
    "handle_logout_request",
]
