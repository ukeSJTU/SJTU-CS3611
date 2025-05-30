"""
Base service class for client services.

This module provides the base class that all service classes inherit from,
providing common functionality for request construction and sending.
"""

from typing import TYPE_CHECKING

from src.common.logger import logger

if TYPE_CHECKING:
    from ...state import ApplicationState
    from ..connection import ConnectionManager


class BaseService:
    """
    Base class for all client services.

    This class provides common functionality for constructing and sending
    requests to the server through the ConnectionManager.
    """

    def __init__(
        self, connection_manager: "ConnectionManager", app_state: "ApplicationState"
    ) -> None:
        """
        Initialize the base service.

        Args:
            connection_manager: The connection manager for sending messages
            app_state: Application state instance for reading client state
        """
        self._connection_manager = connection_manager
        self._app_state = app_state
        logger.debug(f"{self.__class__.__name__} initialized")

    @property
    def is_connected(self) -> bool:
        """Check if connected to server."""
        return self._connection_manager.is_connected

    @property
    def is_authenticated(self) -> bool:
        """Check if user is authenticated."""
        return self._app_state.is_authenticated()
