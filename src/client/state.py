import threading
from enum import Enum, auto
from typing import Any, Callable, List, Optional

from src.common.logger import logger


class NotificationType(Enum):
    """Types of state change notifications that can be sent to listeners."""

    # Authentication state changes
    AUTH_STATE_CHANGED = auto()
    REGISTRATION_RESULT = auto()

    # Message related notifications
    NEW_PRIVATE_MESSAGE = auto()
    NEW_GROUP_MESSAGE = auto()
    MESSAGE_DELIVERED = auto()
    MESSAGE_HISTORY_UPDATED = auto()

    # Group related notifications
    GROUP_CREATED = auto()
    GROUP_JOINED = auto()
    GROUP_LEFT = auto()
    GROUP_MEMBER_JOINED = auto()
    GROUP_MEMBER_LEFT = auto()

    # User status notifications
    USER_STATUS_CHANGED = auto()
    USER_STATUS_BATCH_UPDATE = auto()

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

        # Notification system
        self._notification_callbacks: List[NotificationCallback] = []

        logger.debug(f"ApplicationState initialized: {self}")

    def __str__(self) -> str:
        """Return a string representation of the application state."""
        # TODO: consider a safer approach to print the application state in production
        # TODO: add more fields to the application state
        return (
            f"ApplicationState("
            f"authenticated={self._authenticated}, "
            f"user_id={self._user_id if self._user_id else None}, "
            f"username={self._username if self._username else None}, "
            f"auth_token={self._auth_token if self._auth_token else None}"
            f")"
        )

    def __repr__(self) -> str:
        """Return a string representation of the application state."""
        return self.__str__()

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

    def is_authenticated(self) -> bool:
        """
        Check if the user is authenticated.

        Returns:
            True if the user is authenticated, False otherwise.
        """
        with self._lock:
            return self._authenticated

    def set_registration_result(
        self, success: bool, message: str, user_id: Optional[str] = None
    ) -> None:
        """
        Set the result of a registration attempt.

        Args:
            success: Whether the registration was successful.
            message: The message from the server.
            user_id: The user ID assigned by the server if successful.
        """
        # 1. Acquire the lock
        with self._lock:
            # 2. Store the registration result
            self._registration_result = {
                "success": success,
                "message": message,
                "user_id": user_id,
            }
            # 3. Release the lock
            # 4. Notify listeners of REGISTRATION_RESULT
            # 5. Log the registration result
            self._notify_listeners(
                NotificationType.REGISTRATION_RESULT, self._registration_result
            )
            logger.debug(f"Registration result: {self._registration_result}")
            # pass
