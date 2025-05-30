from typing import Optional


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
