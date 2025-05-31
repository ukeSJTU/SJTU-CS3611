import threading
from datetime import datetime
from enum import Enum, auto
from typing import Any, Callable, Dict, List, Optional

from src.common.logger import logger
from src.common.models import PrivateChatMessage, UserId, UserStatusInfo


class NotificationType(Enum):
    """Types of state change notifications that can be sent to listeners."""

    # Authentication state changes
    AUTH_STATE_CHANGED = auto()
    REGISTRATION_RESULT = auto()

    # User status notifications
    USER_STATUS_CHANGED = auto()
    USER_STATUS_BATCH_UPDATE = auto()

    # Private chat message notifications
    MESSAGE_RECEIVED = auto()
    MESSAGE_SENT = auto()
    MESSAGE_DELETED = auto()
    CONVERSATION_UPDATED = auto()
    MESSAGES_BATCH_UPDATE = auto()

    # Error notifications
    ERROR_OCCURRED = auto()


NotificationCallback = Callable[[NotificationType, Any], None]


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
        self._user_id: Optional[str] = None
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

        # Private chat message storage
        # Key: conversation_id (sorted user IDs), Value: list of messages
        self._conversations: Dict[str, List[PrivateChatMessage]] = {}
        # Key: message_id, Value: PrivateChatMessage for quick lookup
        self._messages_by_id: Dict[str, PrivateChatMessage] = {}
        # Key: user_id, Value: set of conversation_ids involving this user
        self._user_conversations: Dict[UserId, set[str]] = {}

        # Notification system
        self._notification_callbacks: List[NotificationCallback] = []

        logger.debug(f"ApplicationState initialized: {self}")

    def __str__(self) -> str:
        """Return a string representation of the application state."""
        # TODO: consider a safer approach to print the application state in production
        # TODO: add more fields to the application state
        conversation_count = len(self._conversations)
        message_count = len(self._messages_by_id)
        return (
            f"ApplicationState("
            f"authenticated={self._authenticated}, "
            f"user_id={self._user_id if self._user_id else None}, "
            f"username={self._username if self._username else None}, "
            f"auth_token={self._auth_token if self._auth_token else None}, "
            f"conversations={conversation_count}, "
            f"messages={message_count}"
            f")"
        )

    def __repr__(self) -> str:
        """Return a string representation of the application state."""
        return self.__str__()

    # Utility methods for private chat

    def _get_conversation_id(self, user_id1: UserId, user_id2: UserId) -> str:
        """
        Generate a consistent conversation ID for two users.

        Args:
            user_id1: First user ID
            user_id2: Second user ID

        Returns:
            Conversation ID string
        """
        # Sort user IDs to ensure consistent conversation ID regardless of order
        sorted_ids = sorted([str(user_id1), str(user_id2)])
        return f"conv_{sorted_ids[0]}_{sorted_ids[1]}"

    def _add_user_to_conversation(self, user_id: UserId, conversation_id: str) -> None:
        """
        Add a user to a conversation mapping.

        Args:
            user_id: User ID to add
            conversation_id: Conversation ID
        """
        if user_id not in self._user_conversations:
            self._user_conversations[user_id] = set()
        self._user_conversations[user_id].add(conversation_id)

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
                self._user_id = user_id
                self._username = username
                self._auth_token = token
            else:
                # Clear auth data on logout
                self._user_id = None
                self._username = None
                self._auth_token = None
                # Clear message data on logout
                self._conversations.clear()
                self._messages_by_id.clear()
                self._user_conversations.clear()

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
                "user_id": self._user_id,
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

    # Private chat message methods

    def add_message(self, message: PrivateChatMessage, is_sent: bool = False) -> None:
        """
        Add a new private chat message to the state.

        Args:
            message: The PrivateChatMessage to add
            is_sent: True if this is a message we sent, False if received
        """
        with self._lock:
            # Get conversation ID
            conversation_id = self._get_conversation_id(
                message.sender_user_id, message.recipient_user_id
            )

            # Initialize conversation if it doesn't exist
            if conversation_id not in self._conversations:
                self._conversations[conversation_id] = []

            # Add message to conversation (maintain chronological order)
            self._conversations[conversation_id].append(message)
            self._conversations[conversation_id].sort(key=lambda m: m.created_at)

            # Add to quick lookup
            self._messages_by_id[message.message_id] = message

            # Update user conversation mappings
            self._add_user_to_conversation(message.sender_user_id, conversation_id)
            self._add_user_to_conversation(message.recipient_user_id, conversation_id)

            # Notify listeners
            notification_type = (
                NotificationType.MESSAGE_SENT
                if is_sent
                else NotificationType.MESSAGE_RECEIVED
            )
            message_data = {
                "message": message,
                "conversation_id": conversation_id,
                "is_sent": is_sent,
            }
            self._notify_listeners(notification_type, message_data)

            # Also notify of conversation update
            self._notify_listeners(
                NotificationType.CONVERSATION_UPDATED,
                {
                    "conversation_id": conversation_id,
                    "last_message": message,
                },
            )

            logger.debug(
                f"Added message {message.message_id} to conversation {conversation_id}"
            )

    def add_messages_batch(self, messages: List[PrivateChatMessage]) -> None:
        """
        Add multiple messages to the state efficiently.

        Args:
            messages: List of PrivateChatMessage objects to add
        """
        with self._lock:
            updated_conversations = set()

            for message in messages:
                # Get conversation ID
                conversation_id = self._get_conversation_id(
                    message.sender_user_id, message.recipient_user_id
                )

                # Initialize conversation if it doesn't exist
                if conversation_id not in self._conversations:
                    self._conversations[conversation_id] = []

                # Add message to conversation
                self._conversations[conversation_id].append(message)
                updated_conversations.add(conversation_id)

                # Add to quick lookup
                self._messages_by_id[message.message_id] = message

                # Update user conversation mappings
                self._add_user_to_conversation(message.sender_user_id, conversation_id)
                self._add_user_to_conversation(
                    message.recipient_user_id, conversation_id
                )

            # Sort all updated conversations by timestamp
            for conversation_id in updated_conversations:
                self._conversations[conversation_id].sort(key=lambda m: m.created_at)

            # Notify listeners
            self._notify_listeners(
                NotificationType.MESSAGES_BATCH_UPDATE,
                {
                    "messages": messages,
                    "updated_conversations": list(updated_conversations),
                },
            )

            logger.debug(f"Added {len(messages)} messages in batch update")

    def get_conversation_messages(
        self, user_id1: UserId, user_id2: UserId
    ) -> List[PrivateChatMessage]:
        """
        Get all messages in a conversation between two users.

        Args:
            user_id1: First user ID
            user_id2: Second user ID

        Returns:
            List of PrivateChatMessage objects in chronological order
        """
        with self._lock:
            conversation_id = self._get_conversation_id(user_id1, user_id2)
            return list(self._conversations.get(conversation_id, []))

    def get_message_by_id(self, message_id: str) -> Optional[PrivateChatMessage]:
        """
        Get a message by its ID.

        Args:
            message_id: The message ID to look up

        Returns:
            PrivateChatMessage if found, None otherwise
        """
        with self._lock:
            return self._messages_by_id.get(message_id)

    def delete_message(self, message_id: str) -> bool:
        """
        Delete a message from the state.

        Args:
            message_id: The message ID to delete

        Returns:
            True if message was found and deleted, False otherwise
        """
        with self._lock:
            message = self._messages_by_id.get(message_id)
            if not message:
                return False

            # Remove from quick lookup
            del self._messages_by_id[message_id]

            # Remove from conversation
            conversation_id = self._get_conversation_id(
                message.sender_user_id, message.recipient_user_id
            )
            if conversation_id in self._conversations:
                self._conversations[conversation_id] = [
                    m
                    for m in self._conversations[conversation_id]
                    if m.message_id != message_id
                ]

                # Remove conversation if empty
                if not self._conversations[conversation_id]:
                    del self._conversations[conversation_id]
                    # Clean up user conversation mappings
                    for user_id in [message.sender_user_id, message.recipient_user_id]:
                        if user_id in self._user_conversations:
                            self._user_conversations[user_id].discard(conversation_id)

            # Notify listeners
            self._notify_listeners(
                NotificationType.MESSAGE_DELETED,
                {
                    "message_id": message_id,
                    "conversation_id": conversation_id,
                },
            )

            logger.debug(f"Deleted message {message_id}")
            return True

    def get_conversations_for_user(self, user_id: UserId) -> List[Dict[str, Any]]:
        """
        Get all conversations involving a user.

        Args:
            user_id: The user ID to get conversations for

        Returns:
            List of conversation info dictionaries
        """
        with self._lock:
            conversations = []
            conversation_ids = self._user_conversations.get(user_id, set())

            for conversation_id in conversation_ids:
                messages = self._conversations.get(conversation_id, [])
                if messages:
                    # Get the other user in the conversation
                    last_message = messages[-1]
                    other_user_id = (
                        last_message.recipient_user_id
                        if last_message.sender_user_id == user_id
                        else last_message.sender_user_id
                    )

                    conversations.append(
                        {
                            "conversation_id": conversation_id,
                            "other_user_id": other_user_id,
                            "last_message": last_message,
                            "message_count": len(messages),
                            "last_message_time": last_message.created_at,
                        }
                    )

            # Sort by last message time, most recent first
            conversations.sort(key=lambda c: c["last_message_time"], reverse=True)
            return conversations

    def get_conversation_count(self) -> int:
        """
        Get the total number of active conversations.

        Returns:
            Number of active conversations
        """
        with self._lock:
            return len(self._conversations)

    def get_total_message_count(self) -> int:
        """
        Get the total number of messages stored.

        Returns:
            Total number of messages
        """
        with self._lock:
            return len(self._messages_by_id)

    def clear_all_messages(self) -> None:
        """Clear all messages and conversations from the state."""
        with self._lock:
            self._conversations.clear()
            self._messages_by_id.clear()
            self._user_conversations.clear()
            logger.debug("Cleared all messages and conversations")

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
                "timestamp": datetime.now(),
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
