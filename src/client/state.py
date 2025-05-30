import threading
from typing import Optional

from src.common.logger import logger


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

    def is_authenticated(self) -> bool:
        """
        Check if the user is authenticated.

        Returns:
            True if the user is authenticated, False otherwise.
        """
        with self._lock:
            return self._authenticated
