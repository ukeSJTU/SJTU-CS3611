import threading
from dataclasses import dataclass
from datetime import UTC, datetime
from enum import Enum, auto
from typing import Any, Callable, Dict, List, Literal, NewType, Optional, Union

from pydantic import BaseModel, ConfigDict, Field

from src.common.logger import logger
from src.common.models import (
    Group,
    GroupChatMessage,
    GroupChatMessageStatus,
    GroupId,
    GroupMember,
    GroupUserRole,
    PrivateChatMessage,
    PrivateChatMessageStatus,
    UserId,
    UserStatusInfo,
)

PrivateChatID = NewType("PrivateChatID", str)


class NotificationType(Enum):
    """Types of state change notifications that can be sent to listeners."""

    # Authentication state changes
    AUTH_STATE_CHANGED = auto()
    REGISTRATION_RESULT = auto()

    # User status notifications
    USER_STATUS_CHANGED = auto()
    USER_STATUS_BATCH_UPDATE = auto()

    # Private chat message notifications
    PRIVATE_MESSAGE_RECEIVED = auto()
    PRIVATE_MESSAGE_SENT = auto()
    PRIVATE_MESSAGE_SENT_ACK = auto()
    PRIVATE_MESSAGE_DELETED = auto()
    PRIVATE_CONVERSATION_UPDATED = auto()

    # Group chat notifications
    GROUP_CHAT_CREATED = auto()
    GROUP_CHAT_UPDATED = auto()
    GROUP_MESSAGE_RECEIVED = auto()
    GROUP_MESSAGE_SENT = auto()
    GROUP_MESSAGE_SENT_ACK = auto()
    GROUP_MESSAGE_RECALLED = auto()
    GROUP_MEMBER_ADDED = auto()
    GROUP_MEMBER_REMOVED = auto()
    ALL_GROUPS_UPDATED = auto()

    # Error notifications
    ERROR_OCCURRED = auto()


NotificationCallback = Callable[[NotificationType, Any], None]


@dataclass
class ConversationMetadata:
    """
    Metadata for a private conversation.
    """

    conversation_id: PrivateChatID
    peer_user_id: UserId
    last_message: Optional[PrivateChatMessage] = (
        None  # This is None if there is no message in the conversation
    )
    last_message_timestamp: Optional[datetime] = (
        None  # This is None if there is no message in the conversation
    )
    unread_message_count: int = 0
    conversation_type: Literal["plaintext", "e2ee"] = "plaintext"


class PrivateChatStateData(BaseModel):
    """Stores all client-side data for a single private chat."""

    model_config = ConfigDict(arbitrary_types_allowed=True)

    messages: List[PrivateChatMessage] = Field(default_factory=list)
    metadata: ConversationMetadata


class GroupClientMetadata(BaseModel):
    """Client-side metadata for a group chat."""

    unread_count: int = 0
    last_read_message_id: Optional[str] = None
    last_message_timestamp: Optional[datetime] = None
    last_message_preview: Optional[str] = (
        None  # Store the last message text for quick display
    )


class GroupChatStateData(BaseModel):
    """Stores all client-side data for a single group chat."""

    group_info: Group
    members: List[GroupMember] = Field(default_factory=list)
    messages: List[GroupChatMessage] = Field(default_factory=list)
    client_metadata: GroupClientMetadata = Field(default_factory=GroupClientMetadata)


class ApplicationState:
    """
    Thread-safe repository for all client-side application data.

    This class stores the client's authentication state, conversations,
    messages, group memberships, and user statuses. It provides methods
    to securely access and modify this state, and implements a notification
    system to inform the UI of data changes.
    """

    def __init__(self) -> None:
        """Initialize the application state with default values."""
        # Authentication state
        self._authenticated = False
        self._user_id: Optional[UserId] = None
        self._username: Optional[str] = None
        self._auth_token: Optional[str] = None

        # Thread safety
        self._lock = threading.RLock()  # Reentrant lock for thread safety

        # Last error information
        self._last_error: Optional[Dict[str, Any]] = None

        # Registration state
        self._registration_result: Optional[Dict[str, Any]] = None
        self._registered_username: Optional[str] = (
            None  # Store username after successful registration
        )

        # User status cache
        self._user_statuses: Dict[UserId, UserStatusInfo] = {}

        # Private chat storage
        self._private_chats: Dict[PrivateChatID, PrivateChatStateData] = {}

        # Group chat storage
        self._group_chats: Dict[GroupId, GroupChatStateData] = {}

        # Message ID mappings (for both private and group messages)
        self._messages_by_server_message_id: Dict[
            str, Union[PrivateChatMessage, GroupChatMessage]
        ] = {}
        self._messages_by_client_message_id: Dict[
            str, Union[PrivateChatMessage, GroupChatMessage]
        ] = {}

        # Notification system
        self._notification_callbacks: List[NotificationCallback] = []

        logger.debug(f"ApplicationState initialized: {self}")

    def __str__(self) -> str:
        """Return a string representation of the application state."""
        # TODO: consider a safer approach to print the application state in production
        private_chat_count = len(self._private_chats)
        group_chat_count = len(self._group_chats)
        message_count = len(self._messages_by_server_message_id) + len(
            self._messages_by_client_message_id
        )
        return (
            f"ApplicationState("
            f"authenticated={self._authenticated}, "
            f"user_id={self._user_id if self._user_id else None}, "
            f"username={self._username if self._username else None}, "
            f"auth_token={self._auth_token if self._auth_token else None}, "
            f"private_chats={private_chat_count}, "
            f"group_chats={group_chat_count}, "
            f"messages={message_count}"
            f")"
        )

    def __repr__(self) -> str:
        """Return a string representation of the application state."""
        return self.__str__()

    # Utility methods for private chat

    def _get_private_chat_id(self, user_id1: UserId, user_id2: UserId) -> PrivateChatID:
        """
        Generate a consistent conversation ID for two users.

        Args:
            user_id1: First user ID
            user_id2: Second user ID

        Returns:
            Private chat ID string
        """
        # Sort user IDs to ensure consistent conversation ID regardless of order
        sorted_ids = sorted([str(user_id1), str(user_id2)])
        return PrivateChatID(f"conv_{sorted_ids[0]}_{sorted_ids[1]}")

    # Notification system methods

    def add_notification_listener(self, callback: NotificationCallback) -> None:
        """
        Add a listener for state change notifications.

        Args:
            callback: Function to call when state changes occur.
        """
        with self._lock:
            self._notification_callbacks.append(callback)
            logger.debug(f"Added notification listener: {callback}")

    def remove_notification_listener(self, callback: NotificationCallback) -> None:
        """
        Remove a previously added notification listener.

        Args:
            callback: The callback function to remove.
        """
        with self._lock:
            try:
                self._notification_callbacks.remove(callback)
                logger.debug(f"Removed notification listener: {callback}")
            except ValueError:
                logger.debug(f"Attempted to remove non-existent listener: {callback}")

    def _notify_listeners(
        self, notification_type: NotificationType, data: Any = None
    ) -> None:
        """
        Notify all listeners of a state change.

        Args:
            notification_type: The type of notification.
            data: Optional data relevant to the notification.
        """
        with self._lock:
            for callback in self._notification_callbacks:
                try:
                    callback(notification_type, data)
                except Exception as e:
                    import traceback

                    logger.error(f"Error in notification callback: {e}")
                    logger.error(traceback.format_exc())

    # Authentication state methods

    def set_authenticated(
        self,
        authenticated: bool,
        user_id: Optional[str] = None,
        username: Optional[str] = None,
        token: Optional[str] = None,
    ) -> None:
        """
        Set the authentication state.

        Args:
            authenticated: Whether the user is authenticated.
            user_id: The ID of the authenticated user.
            username: The username of the authenticated user.
            token: The authentication token.
        """
        with self._lock:
            self._authenticated = authenticated

            if authenticated:
                self._user_id = UserId(user_id) if user_id else None
                self._username = username
                self._auth_token = token
            else:
                # Clear auth data on logout
                self._user_id = None
                self._username = None
                self._auth_token = None
                # Clear message data on logout
                self._private_chats.clear()
                self._group_chats.clear()
                self._messages_by_server_message_id.clear()
                self._messages_by_client_message_id.clear()

        # Notify listeners of authentication state change
        auth_data = {
            "authenticated": authenticated,
            "user_id": user_id,
            "username": username,
        }
        self._notify_listeners(NotificationType.AUTH_STATE_CHANGED, auth_data)

        if authenticated:
            logger.info(f"User authenticated: {username} (ID: {user_id})")
        else:
            logger.info("User logged out, cleared all message data")

    def is_authenticated(self) -> bool:
        """
        Check if the user is authenticated.

        Returns:
            True if the user is authenticated, False otherwise.
        """
        with self._lock:
            return self._authenticated

    def get_auth_info(self) -> Dict[str, Optional[str]]:
        """
        Get the current authentication information.

        Returns:
            Dictionary containing authenticated status, user_id, username, and token.
        """
        with self._lock:
            return {
                "authenticated": str(self._authenticated),
                "user_id": str(self._user_id) if self._user_id else None,
                "username": self._username,
                "token": self._auth_token,
            }

    def set_registration_result(
        self,
        success: bool,
        message: str,
        user_id: Optional[str] = None,
    ) -> None:
        """
        Set the result of a registration attempt.

        Args:
            success: Whether the registration was successful.
            message: The message from the server.
            user_id: The user ID assigned by the server if successful.
        """
        with self._lock:
            self._registration_result = {
                "success": success,
                "message": message,
                "user_id": user_id,
            }
            self._notify_listeners(
                NotificationType.REGISTRATION_RESULT, self._registration_result
            )
            logger.debug(f"Registration result: {self._registration_result}")

    def get_registration_result(self) -> Optional[Dict[str, Any]]:
        """
        Get the last registration result.

        Returns:
            Dictionary with registration result, or None if no result.
        """
        with self._lock:
            if self._registration_result:
                return dict(self._registration_result)
            return None

    def get_registered_username_for_autofill(self) -> Optional[str]:
        """
        Get the username from successful registration for auto-filling login form.

        Returns:
            The registered username, or None if no successful registration.
        """
        with self._lock:
            return self._registered_username

    def clear_registered_username_autofill(self) -> None:
        """Clear the stored registered username after it has been used for auto-fill."""
        with self._lock:
            self._registered_username = None
            logger.debug("Cleared registered username for auto-fill")

    # User status methods

    def update_user_status(
        self,
        user_status: UserStatusInfo,
    ) -> None:
        """
        Update the status of a user.

        Args:
            user_status: The UserStatusInfo object to update.
        """
        with self._lock:
            # Store in user statuses dictionary
            self._user_statuses[user_status.user_id] = user_status

            # Notify listeners
            self._notify_listeners(NotificationType.USER_STATUS_CHANGED, user_status)

            logger.debug(f"Updated status for user {user_status}")

    def update_user_statuses(self, statuses: List[UserStatusInfo]) -> None:
        """
        Update the statuses of multiple users at once.

        Args:
            statuses: List of UserStatus objects to update.
        """
        with self._lock:
            # Update each status
            for status in statuses:
                self._user_statuses[status.user_id] = status

            # Notify listeners with batch update
            self._notify_listeners(NotificationType.USER_STATUS_BATCH_UPDATE, statuses)

            logger.debug(f"Updated statuses for {len(statuses)} users")

    def get_user_status(self, user_id: UserId) -> Optional[UserStatusInfo]:
        """
        Get the status of a specific user.

        Args:
            user_id: The ID of the user.

        Returns:
            The UserStatus if found, None otherwise.
        """
        with self._lock:
            return self._user_statuses.get(user_id)

    def get_user_statuses(self) -> Dict[UserId, UserStatusInfo]:
        """
        Get the status of all known users.

        Returns:
            Dictionary of user IDs to UserStatus objects.
        """
        with self._lock:
            return dict(self._user_statuses)

    # Private chat methods

    def get_private_chat_id_for_peer(self, peer_user_id: UserId) -> PrivateChatID:
        """
        Get the private chat ID for a peer user.

        Args:
            peer_user_id: User ID of the peer.

        Returns:
            PrivateChatID for the conversation with the peer.

        Raises:
            ValueError: If current user ID is not set (not authenticated).
        """
        with self._lock:
            if self._user_id is None:
                logger.error("Unexpected error: User ID is not set")
                raise ValueError("User ID is not set")

            return self._get_private_chat_id(self._user_id, peer_user_id)

    def get_all_private_chats_metadata(self) -> List[ConversationMetadata]:
        """
        Get metadata for all private conversations.

        Returns:
            List of ConversationMetadata objects for all private chats.
        """
        with self._lock:
            return [chat_data.metadata for chat_data in self._private_chats.values()]

    def get_private_chat_data(
        self, chat_id: PrivateChatID
    ) -> Optional[PrivateChatStateData]:
        """
        Get all data for a specific private chat.

        Args:
            chat_id: The private chat ID.

        Returns:
            PrivateChatStateData if found, None otherwise.
        """
        with self._lock:
            return self._private_chats.get(chat_id)

    def get_messages_for_private_chat(
        self,
        chat_id: PrivateChatID,
        limit: int = 50,
        before_timestamp: Optional[datetime] = None,
    ) -> List[PrivateChatMessage]:
        """
        Get messages for a private chat. Returns an empty list if the chat does not exist.

        Args:
            chat_id: The private chat ID.
            limit: Maximum number of messages to return.
            before_timestamp: Only return messages before this timestamp.

        Returns:
            List of PrivateChatMessage objects, most recent first.
        """
        # TODO: use limit and before_timestamp to limit the number of messages returned
        with self._lock:
            chat_data = self._private_chats.get(chat_id)
            if not chat_data:
                return []

            messages = list(chat_data.messages)
            messages.sort(key=lambda m: m.created_at, reverse=True)  # Most recent first

            if before_timestamp:
                messages = [m for m in messages if m.created_at < before_timestamp]

            return messages[:limit] if limit > 0 else messages

    def add_private_message(
        self, message: PrivateChatMessage, is_sent: bool = False
    ) -> None:
        """
        Add a new private chat message to the state.

        If is_sent is True, the message.message_id is assumed to be a client_message_id.
        If is_sent is False, the message.message_id is assumed to be a server_message_id.

        Args:
            message: The PrivateChatMessage to add.
            is_sent: True if this is a message sent by the current user (pending server ack).
        """
        with self._lock:
            chat_id = self._get_private_chat_id(
                message.sender_user_id, message.recipient_user_id
            )

            # Get or create chat data
            if chat_id not in self._private_chats:
                peer_user_id = (
                    message.recipient_user_id
                    if message.sender_user_id == self._user_id
                    else message.sender_user_id
                )

                # Create new chat data with this message
                self._private_chats[chat_id] = PrivateChatStateData(
                    messages=[message],
                    metadata=ConversationMetadata(
                        conversation_id=chat_id,
                        peer_user_id=peer_user_id,
                        last_message=message,
                        last_message_timestamp=message.created_at,
                        unread_message_count=0 if is_sent else 1,
                    ),
                )
            else:
                # Update existing chat data
                chat_data = self._private_chats[chat_id]
                chat_data.messages.append(message)
                chat_data.messages.sort(key=lambda m: m.created_at)

                # Update metadata
                chat_data.metadata.last_message = message
                chat_data.metadata.last_message_timestamp = message.created_at
                if not is_sent:  # Only increment unread count for received messages
                    chat_data.metadata.unread_message_count += 1

            # Store in message ID maps for lookup
            if is_sent:
                self._messages_by_client_message_id[message.message_id] = message
            else:
                self._messages_by_server_message_id[message.message_id] = message

            # Notify listeners
            notification_type = (
                NotificationType.PRIVATE_MESSAGE_SENT
                if is_sent
                else NotificationType.PRIVATE_MESSAGE_RECEIVED
            )

            message_data = {
                "message": message,
                "chat_id": chat_id,
                "is_sent": is_sent,
            }
            self._notify_listeners(notification_type, message_data)

            # Notify about private conversation update
            self._notify_listeners(
                NotificationType.PRIVATE_CONVERSATION_UPDATED,
                {"chat_id": chat_id, "metadata": self._private_chats[chat_id].metadata},
            )

            logger.debug(
                f"Added private message {message.message_id} (is_sent={is_sent}) to chat {chat_id}"
            )

    def confirm_sent_private_message(
        self,
        client_message_id: str,
        server_message_id: str,
        message_timestamp: datetime,
    ) -> Optional[PrivateChatMessage]:
        """
        Confirm a sent private message by updating its ID from client_message_id to server_message_id.

        Moves the message from _messages_by_client_message_id to _messages_by_server_message_id.

        Args:
            client_message_id: The original client-generated message ID.
            server_message_id: The new server-assigned message ID.
            message_timestamp: The server-confirmed timestamp for the message.

        Returns:
            The updated PrivateChatMessage if found and updated, None otherwise.
        """
        with self._lock:
            message_obj = self._messages_by_client_message_id.pop(
                client_message_id, None
            )
            if not message_obj or not isinstance(message_obj, PrivateChatMessage):
                logger.warning(
                    f"Could not find private message with client_id={client_message_id} to confirm."
                )
                return None

            message = message_obj  # Now TypedDict knows this is a PrivateChatMessage
            original_message_id = message.message_id

            # Update the message with server info
            message.message_id = server_message_id
            message.created_at = message_timestamp

            # Move to server messages map
            self._messages_by_server_message_id[server_message_id] = message

            # Update the message in the chat data
            chat_id = self._get_private_chat_id(
                message.sender_user_id, message.recipient_user_id
            )

            chat_data = self._private_chats.get(chat_id)
            if chat_data:
                # Find and replace the message in the messages list
                for i, msg in enumerate(chat_data.messages):
                    if (
                        msg.message_id == original_message_id
                        and msg.sender_user_id == message.sender_user_id
                        and msg.recipient_user_id == message.recipient_user_id
                    ):
                        chat_data.messages[i] = message
                        # Re-sort if timestamp changed significantly
                        chat_data.messages.sort(key=lambda m: m.created_at)
                        break

                # Update metadata if this was the last message
                if (
                    chat_data.metadata.last_message
                    and chat_data.metadata.last_message.message_id
                    == original_message_id
                ):
                    chat_data.metadata.last_message = message
                    chat_data.metadata.last_message_timestamp = message.created_at

            # Notify listeners
            message_data = {
                "message": message,
                "chat_id": chat_id,
                "is_confirmed": True,
                "original_client_message_id": client_message_id,
            }
            self._notify_listeners(
                NotificationType.PRIVATE_MESSAGE_SENT_ACK, message_data
            )

            if chat_data:
                self._notify_listeners(
                    NotificationType.PRIVATE_CONVERSATION_UPDATED,
                    {"chat_id": chat_id, "metadata": chat_data.metadata},
                )

            logger.debug(
                f"Confirmed private message: client_id={client_message_id} -> server_id={server_message_id}"
            )

            return message

    def mark_private_chat_read(self, chat_id: PrivateChatID) -> None:
        """
        Mark all messages in a private chat as read.

        Args:
            chat_id: The private chat ID to mark as read.
        """
        with self._lock:
            chat_data = self._private_chats.get(chat_id)
            if not chat_data:
                logger.warning(f"Cannot mark chat {chat_id} as read: chat not found")
                return

            if chat_data.metadata.unread_message_count > 0:
                chat_data.metadata.unread_message_count = 0

                # Notify about the conversation update
                self._notify_listeners(
                    NotificationType.PRIVATE_CONVERSATION_UPDATED,
                    {"chat_id": chat_id, "metadata": chat_data.metadata},
                )

                logger.debug(f"Marked private chat {chat_id} as read")

    def mark_private_message_recalled(
        self, server_message_id: str
    ) -> Optional[PrivateChatMessage]:
        """
        Mark a private chat message as recalled (deleted).

        Args:
            server_message_id: The server ID of the message to mark as recalled.

        Returns:
            The recalled message if found and marked as recalled, None otherwise.
        """
        with self._lock:
            # Find the message in the server messages map
            message_obj = self._messages_by_server_message_id.get(server_message_id)
            if not message_obj or not isinstance(message_obj, PrivateChatMessage):
                logger.warning(
                    f"Could not find private message with server_id={server_message_id} to mark as recalled."
                )
                return None

            message = message_obj  # Now TypedDict knows this is a PrivateChatMessage

            # Mark the message as recalled
            message.status = PrivateChatMessageStatus.RECALLED
            message.recalled_at = datetime.now(UTC)

            # Find the chat containing this message
            chat_id = self._get_private_chat_id(
                message.sender_user_id, message.recipient_user_id
            )

            chat_data = self._private_chats.get(chat_id)
            if not chat_data:
                logger.warning(
                    f"Cannot find chat {chat_id} for recalled message {server_message_id}"
                )
                return message

            # Notify listeners
            self._notify_listeners(
                NotificationType.PRIVATE_MESSAGE_DELETED,
                {"message": message, "chat_id": chat_id},
            )

            # If this was the last message, we need to update the metadata
            if (
                chat_data.metadata.last_message
                and chat_data.metadata.last_message.message_id == server_message_id
            ):
                # Find the new last message (most recent non-recalled message)
                non_recalled_messages = [
                    m
                    for m in chat_data.messages
                    if m.status == PrivateChatMessageStatus.ACTIVE
                ]
                if non_recalled_messages:
                    # Sort by timestamp, most recent first
                    non_recalled_messages.sort(key=lambda m: m.created_at, reverse=True)
                    chat_data.metadata.last_message = non_recalled_messages[0]
                    chat_data.metadata.last_message_timestamp = non_recalled_messages[
                        0
                    ].created_at
                else:
                    # No non-recalled messages left
                    chat_data.metadata.last_message = None
                    chat_data.metadata.last_message_timestamp = None

                # Notify about the conversation update
                self._notify_listeners(
                    NotificationType.PRIVATE_CONVERSATION_UPDATED,
                    {"chat_id": chat_id, "metadata": chat_data.metadata},
                )

            logger.debug(f"Marked private message {server_message_id} as recalled")
            return message

    # Group chat methods

    def get_group_chat_id(self, group_id: GroupId) -> GroupId:
        """
        Get the group chat ID for a group.

        Args:
            group_id: The ID of the group.

        Returns:
            The group chat ID.
        """
        return group_id

    def get_group_chat_data(self, group_id: GroupId) -> Optional[GroupChatStateData]:
        """
        Get all data for a specific group chat.

        Args:
            group_id: The group chat ID.

        Returns:
            GroupChatStateData if found, None otherwise.
        """
        with self._lock:
            return self._group_chats.get(group_id)

    def get_all_group_chats_data(self) -> List[GroupChatStateData]:
        """
        Get data for all group chats that the user is a member of.

        Returns:
            List of GroupChatStateData objects for all group chats.
        """
        with self._lock:
            return list(self._group_chats.values())

    def get_messages_for_group_chat(
        self,
        group_id: GroupId,
        limit: int = 50,
        before_timestamp: Optional[datetime] = None,
    ) -> List[GroupChatMessage]:
        """
        Get messages for a group chat. Returns an empty list if the chat doesn't exist.

        Args:
            group_id: The group chat ID.
            limit: Maximum number of messages to return.
            before_timestamp: Only return messages before this timestamp.

        Returns:
            List of GroupChatMessage objects, most recent first.
        """
        with self._lock:
            chat_data = self._group_chats.get(group_id)
            if not chat_data:
                return []

            messages = list(chat_data.messages)
            messages.sort(key=lambda m: m.created_at, reverse=True)  # Most recent first

            if before_timestamp:
                messages = [m for m in messages if m.created_at < before_timestamp]

            return messages[:limit] if limit > 0 else messages

    def add_or_update_group(
        self,
        group: Group,
        members: Optional[List[GroupMember]] = None,
    ) -> None:
        """
        Add a new group or update an existing group in the state.

        Args:
            group: The Group object to add or update.
            members: Optional list of GroupMember objects for the group.
        """
        with self._lock:
            is_new_group = group.group_id not in self._group_chats

            if is_new_group:
                # Create new group chat data
                self._group_chats[group.group_id] = GroupChatStateData(
                    group_info=group,
                    members=members or [],
                    messages=[],
                    client_metadata=GroupClientMetadata(),
                )
            else:
                # Update existing group info
                self._group_chats[group.group_id].group_info = group
                if members:
                    self._group_chats[group.group_id].members = members

            # Notify listeners
            notification_type = (
                NotificationType.GROUP_CHAT_CREATED
                if is_new_group
                else NotificationType.GROUP_CHAT_UPDATED
            )
            self._notify_listeners(
                notification_type,
                {"group_id": group.group_id, "group_info": group},
            )

            logger.debug(
                f"{'Created' if is_new_group else 'Updated'} group {group.group_id}: {group.group_name}"
            )

    def add_group_message(
        self, message: GroupChatMessage, is_sent: bool = False
    ) -> None:
        """
        Add a new group chat message to the state.

        Args:
            message: The GroupChatMessage to add.
            is_sent: True if this is a message sent by the current user (pending server ack).
        """
        with self._lock:
            group_id = message.group_id
            group_chat_data = self._group_chats.get(group_id)

            if not group_chat_data:
                logger.warning(
                    f"Cannot add message to group {group_id}: group not found"
                )
                return

            group_chat_data.messages.append(message)
            group_chat_data.messages.sort(key=lambda m: m.created_at)

            # Update client metadata
            group_chat_data.client_metadata.last_message_timestamp = message.created_at
            group_chat_data.client_metadata.last_message_preview = message.content

            # Only increment unread count for received messages
            if not is_sent and message.sender_user_id != self._user_id:
                group_chat_data.client_metadata.unread_count += 1

            # Store in message ID maps for lookup
            if is_sent:
                self._messages_by_client_message_id[message.message_id] = message
            else:
                self._messages_by_server_message_id[message.message_id] = message

            # Notify listeners
            notification_type = (
                NotificationType.GROUP_MESSAGE_SENT
                if is_sent
                else NotificationType.GROUP_MESSAGE_RECEIVED
            )

            message_data = {
                "message": message,
                "group_id": group_id,
                "is_sent": is_sent,
            }
            self._notify_listeners(notification_type, message_data)

            # Notify about group chat update
            self._notify_listeners(
                NotificationType.GROUP_CHAT_UPDATED,
                {
                    "group_id": group_id,
                    "group_info": group_chat_data.group_info,
                    "client_metadata": group_chat_data.client_metadata,
                },
            )

            logger.debug(
                f"Added group message {message.message_id} (is_sent={is_sent}) to group {group_id}"
            )

    def confirm_sent_group_message(
        self,
        client_message_id: str,
        server_message_id: str,
        message_timestamp: datetime,
    ) -> Optional[GroupChatMessage]:
        """
        Confirm a sent group message by updating its ID from client_message_id to server_message_id.

        Args:
            client_message_id: The original client-generated message ID.
            server_message_id: The new server-assigned message ID.
            message_timestamp: The server-confirmed timestamp for the message.

        Returns:
            The updated GroupChatMessage if found and updated, None otherwise.
        """
        with self._lock:
            message_obj = self._messages_by_client_message_id.pop(
                client_message_id, None
            )
            if not message_obj or not isinstance(message_obj, GroupChatMessage):
                logger.warning(
                    f"Could not find group message with client_id={client_message_id} to confirm."
                )
                return None

            message = message_obj  # Now TypedDict knows this is a GroupChatMessage
            original_message_id = message.message_id

            # Update the message with server info
            message.message_id = server_message_id
            message.created_at = message_timestamp

            # Move to server messages map
            self._messages_by_server_message_id[server_message_id] = message

            # Update the message in the chat data
            group_id = message.group_id
            group_chat_data = self._group_chats.get(group_id)

            if group_chat_data:
                # Find and replace the message in the messages list
                for i, msg in enumerate(group_chat_data.messages):
                    if msg.message_id == original_message_id:
                        group_chat_data.messages[i] = message
                        # Re-sort if timestamp changed significantly
                        group_chat_data.messages.sort(key=lambda m: m.created_at)
                        break

            # Notify listeners
            message_data = {
                "message": message,
                "group_id": group_id,
                "is_confirmed": True,
                "original_client_message_id": client_message_id,
            }
            self._notify_listeners(
                NotificationType.GROUP_MESSAGE_SENT_ACK, message_data
            )

            if group_chat_data:
                self._notify_listeners(
                    NotificationType.GROUP_CHAT_UPDATED,
                    {
                        "group_id": group_id,
                        "group_info": group_chat_data.group_info,
                        "client_metadata": group_chat_data.client_metadata,
                    },
                )

            logger.debug(
                f"Confirmed group message: client_id={client_message_id} -> server_id={server_message_id}"
            )

            return message

    def mark_group_chat_read(self, group_id: GroupId) -> None:
        """
        Mark all messages in a group chat as read.

        Args:
            group_id: The group chat ID to mark as read.
        """
        with self._lock:
            group_chat_data = self._group_chats.get(group_id)
            if not group_chat_data:
                logger.warning(
                    f"Cannot mark group chat {group_id} as read: chat not found"
                )
                return

            if group_chat_data.client_metadata.unread_count > 0:
                group_chat_data.client_metadata.unread_count = 0

                # If there are messages, store the ID of the last one as last read
                if group_chat_data.messages:
                    # Get the most recent message
                    latest_message = max(
                        group_chat_data.messages,
                        key=lambda m: m.created_at,
                        default=None,
                    )
                    if latest_message:
                        group_chat_data.client_metadata.last_read_message_id = (
                            latest_message.message_id
                        )

                # Notify about the group chat update
                self._notify_listeners(
                    NotificationType.GROUP_CHAT_UPDATED,
                    {
                        "group_id": group_id,
                        "group_info": group_chat_data.group_info,
                        "client_metadata": group_chat_data.client_metadata,
                    },
                )

                logger.debug(f"Marked group chat {group_id} as read")

    def mark_group_message_recalled(
        self, group_id: GroupId, server_message_id: str
    ) -> Optional[GroupChatMessage]:
        """
        Mark a group chat message as recalled (deleted).

        Args:
            group_id: The group ID where the message was sent
            server_message_id: The server ID of the message to mark as recalled

        Returns:
            The recalled message if found and marked as recalled, None otherwise
        """
        with self._lock:
            # Find the message in the server messages map
            message_obj = self._messages_by_server_message_id.get(server_message_id)
            if not message_obj or not isinstance(message_obj, GroupChatMessage):
                logger.warning(
                    f"Could not find group message with server_id={server_message_id} to mark as recalled."
                )
                return None

            message = message_obj  # Now TypedDict knows this is a GroupChatMessage

            # Mark the message as recalled
            message.status = GroupChatMessageStatus.RECALLED
            message.recalled_at = datetime.now(UTC)

            # Find the group containing this message
            group_chat_data = self._group_chats.get(group_id)
            if not group_chat_data:
                logger.warning(
                    f"Cannot find group {group_id} for recalled message {server_message_id}"
                )
                return message

            # Notify listeners
            self._notify_listeners(
                NotificationType.GROUP_MESSAGE_RECALLED,
                {"message": message, "group_id": group_id},
            )

            # Update client metadata
            if (
                group_chat_data.client_metadata.last_message_preview
                and group_chat_data.messages
            ):
                # Find the new last active message
                active_messages = [
                    m
                    for m in group_chat_data.messages
                    if m.status == GroupChatMessageStatus.ACTIVE
                ]
                if active_messages:
                    # Sort by timestamp, most recent first
                    active_messages.sort(key=lambda m: m.created_at, reverse=True)
                    latest_message = active_messages[0]
                    group_chat_data.client_metadata.last_message_preview = (
                        latest_message.content
                    )
                    group_chat_data.client_metadata.last_message_timestamp = (
                        latest_message.created_at
                    )

                # Notify about the group chat update
                self._notify_listeners(
                    NotificationType.GROUP_CHAT_UPDATED,
                    {
                        "group_id": group_id,
                        "group_info": group_chat_data.group_info,
                        "client_metadata": group_chat_data.client_metadata,
                    },
                )

            logger.debug(f"Marked group message {server_message_id} as recalled")
            return message

    # Global message lookup methods

    def get_message_by_client_message_id(
        self, message_id: str
    ) -> Optional[Union[PrivateChatMessage, GroupChatMessage]]:
        """
        Get a message by its client-generated ID (for messages pending server acknowledgment).

        Args:
            message_id: The client-generated message ID to look up.

        Returns:
            PrivateChatMessage or GroupChatMessage if found, None otherwise.
        """
        with self._lock:
            return self._messages_by_client_message_id.get(message_id)

    def get_message_by_server_message_id(
        self, message_id: str
    ) -> Optional[Union[PrivateChatMessage, GroupChatMessage]]:
        """
        Get a message by its server-assigned ID.

        Args:
            message_id: The server-assigned message ID to look up.

        Returns:
            PrivateChatMessage or GroupChatMessage if found, None otherwise.
        """
        with self._lock:
            return self._messages_by_server_message_id.get(message_id)

    # Error handling methods

    def set_error(self, error_code: int, error_message: str) -> None:
        """
        Set the last error information.

        Args:
            error_code: The error code.
            error_message: The error message.
        """
        with self._lock:
            self._last_error = {
                "error_code": error_code,
                "error_message": error_message,
                "timestamp": datetime.now(UTC),
            }

            # Notify listeners
            self._notify_listeners(NotificationType.ERROR_OCCURRED, self._last_error)

            logger.error(f"Error occurred: [{error_code}] {error_message}")

    def clear_error(self) -> None:
        """Clear the last error information."""
        with self._lock:
            self._last_error = None

        logger.debug("Cleared error information")

    def get_last_error(self) -> Optional[Dict[str, Any]]:
        """
        Get the last error information.

        Returns:
            Dictionary with error_code and error_message, or None if no error.
        """
        with self._lock:
            if self._last_error:
                return dict(self._last_error)
            return None

    def update_all_available_groups(self, groups: List[dict]) -> None:
        """
        Update the list of all available groups on the server.

        Args:
            groups: List of dictionaries with group information from the server
        """
        from streamlit.runtime.scriptrunner import get_script_run_ctx

        with self._lock:
            # This method is called from a handler, but we need to update Streamlit's session state
            # We use a notification to let the UI know about the update
            self._notify_listeners(NotificationType.ALL_GROUPS_UPDATED, groups)

            # If we're in a Streamlit context, update the session state directly
            ctx = get_script_run_ctx()
            if ctx is not None and hasattr(ctx, "session_id"):
                import streamlit as st

                if "all_groups" in st.session_state:
                    st.session_state.all_groups = groups

            logger.debug(f"Updated list of all available groups: {len(groups)} groups")

    def is_user_admin_of_group(self, group_id: GroupId, user_id: UserId) -> bool:
        """
        Check if a user is an admin of a group.

        Args:
            group_id: The group ID to check
            user_id: The user ID to check

        Returns:
            True if the user is an admin of the group, False otherwise
        """
        with self._lock:
            group_data = self._group_chats.get(group_id)
            if not group_data:
                return False

            for member in group_data.members:
                if member.user_id == user_id and member.role == GroupUserRole.ADMIN:
                    return True

            return False

    def is_user_member_of_group(self, group_id: GroupId, user_id: UserId) -> bool:
        """
        Check if a user is a member of a group.

        Args:
            group_id: The group ID to check
            user_id: The user ID to check

        Returns:
            True if the user is a member of the group, False otherwise
        """
        with self._lock:
            group_data = self._group_chats.get(group_id)
            if not group_data:
                return False

            for member in group_data.members:
                if member.user_id == user_id:
                    return True

            return False

    def get_user_role_in_group(
        self, group_id: GroupId, user_id: UserId
    ) -> Optional[GroupUserRole]:
        """
        Get a user's role in a group.

        Args:
            group_id: The group ID to check
            user_id: The user ID to check

        Returns:
            The user's role in the group, or None if the user is not a member
        """
        with self._lock:
            group_data = self._group_chats.get(group_id)
            if not group_data:
                return None

            for member in group_data.members:
                if member.user_id == user_id:
                    return member.role

            return None
