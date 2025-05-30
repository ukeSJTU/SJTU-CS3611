"""
Base classes and context for message handlers.

This module contains the core HandlerContext class and common utilities
used by all message handlers in the chat server.
"""

from src.server.communication import IClientCommunicator
from src.server.database.storage import IStorage
from src.server.session import ClientSessionInfo, SessionManager


class HandlerContext:
    """Context object passed to message handlers with required dependencies."""

    def __init__(
        self,
        storage: IStorage,
        session_manager: SessionManager,
        current_session: ClientSessionInfo,
        communicator: IClientCommunicator,
    ) -> None:
        """
        Initialize the HandlerContext with the given dependencies.

        Args:
            storage: Access to the database (include sqlite and redis)
            session_manager: Manages client sessions
            current_session: The current client session
            communicator: Sends messages to the client (one-to-one or one-to-many)
        """
        self.storage = storage
        self.session_manager = session_manager
        self.current_session = current_session
        self.communicator = communicator
