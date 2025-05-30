from typing import Optional

from src.client.state import ApplicationState
from src.common.config import ClientConfig


class ClientCore:
    """
    The main client core that orchestrates all client operations.

    This class provides a high-level API for the UI layer and coordinates
    between connection management, encryption, and application state.
    """

    def __init__(
        self, client_config: ClientConfig, app_state: Optional[ApplicationState] = None
    ) -> None:
        """
        Initialize the ClientCore.

        Args:
            client_config: The client configuration object.
            app_state: Optional ApplicationState instance. If not provided, a new one will be created.
        """
        self._client_config = client_config

        # Initialize application state
        self.app_state = app_state if app_state is not None else ApplicationState()
