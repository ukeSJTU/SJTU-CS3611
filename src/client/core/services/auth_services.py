"""
Authentication service for client core operations.

This module provides methods for user authentication and registration.
"""

from typing import TYPE_CHECKING

from src.common.logger import logger
from src.utils.protocol import (
    LoginRequestMessage,
    LoginRequestPayload,
    LogoutRequestMessage,
    LogoutRequestPayload,
    MessageType,
    RegisterRequestMessage,
    RegisterRequestPayload,
)
from src.utils.protocol.unions import AnyMessage

from .base_services import BaseService, PostActionStrategy

if TYPE_CHECKING:
    from ...state import ApplicationState
    from ..client import ClientCore
    from ..connection import ConnectionManager


class AuthService(BaseService):
    """
    Service for handling authentication operations.

    This service encapsulates the logic for user registration, login, and logout.
    """

    def __init__(
        self,
        connection_manager: "ConnectionManager",
        app_state: "ApplicationState",
    ) -> None:
        """
        Initialize the AuthService.

        Args:
            connection_manager: The connection manager for sending messages
            app_state: Application state instance for reading client state
        """
        super().__init__(connection_manager, app_state)

    def register(self, username: str, password: str) -> bool:
        """
        Register a new user account.

        Args:
            username: Desired username
            password: Password for the account

        Returns:
            bool: True if request was sent successfully
        """
        if not self.is_connected:
            logger.error("AuthService: Cannot register - not connected to server")
            return False

        try:
            # Store username for registration response handling
            self._app_state._registered_username = username

            # Create register request
            payload = RegisterRequestPayload(
                username=username,
                password=password,
            )
            envelope = RegisterRequestMessage(
                type=MessageType.REGISTER_REQUEST, payload=payload
            )

            success = self._connection_manager.send_message(envelope)
            if success:
                logger.info(
                    f"AuthService: Sent registration request for user {username} and saving username as {self._app_state._registered_username}"
                )
            else:
                # Clear stored username if sending failed
                self._app_state._registered_username = None
            return success

        except Exception as e:
            logger.error(f"AuthService: Error sending registration request: {e}")
            # Clear stored username on error
            self._app_state._registered_username = None
            return False

    def login(self, username: str, password: str) -> bool:
        """
        Log in to the server.

        Args:
            username: User's username
            password: User's password

        Returns:
            bool: True if request was sent successfully
        """
        if not self.is_connected:
            logger.error("AuthService: Cannot login - not connected to server")
            return False

        try:
            # Create login request
            payload = LoginRequestPayload(
                username=username,
                password=password,
            )
            envelope = LoginRequestMessage(
                type=MessageType.LOGIN_REQUEST, payload=payload
            )

            success = self._connection_manager.send_message(envelope)
            if success:
                logger.info(f"AuthService: Sent login request for user {username}")
            return success

        except Exception as e:
            logger.error(f"AuthService: Error sending login request: {e}")
            return False

    def logout(self) -> bool:
        """
        Log out from the server.

        Returns:
            bool: True if request was sent successfully
        """
        if not self.is_connected:
            logger.error("AuthService: Cannot logout - not connected to server")
            return False

        try:
            # Create logout request
            payload = LogoutRequestPayload()
            envelope = LogoutRequestMessage(
                type=MessageType.LOGOUT_REQUEST, payload=payload
            )

            success = self._connection_manager.send_message(envelope)
            if success:
                logger.info("AuthService: Sent logout request")
            return success

        except Exception as e:
            logger.error(f"AuthService: Error sending logout request: {e}")
            return False


class RetrieveUserStatusPostActionStrategy(PostActionStrategy):
    """Strategy to retrieve user statuses after successful login."""

    def should_execute(
        self, message: AnyMessage, app_state: "ApplicationState"
    ) -> bool:
        """
        Determine if this post-action should execute.

        Args:
            message: The message that triggered this post-action
            app_state: The current application state

        Returns:
            bool: True if we should execute this post-action
        """
        # Check if this is a successful login response
        if message.type != MessageType.LOGIN_RESPONSE:
            return False

        payload = message.payload
        if not hasattr(payload, "success") or not payload.success:
            return False

        return True

    def execute(self, client_core: "ClientCore", message: AnyMessage) -> None:
        """
        Execute the post-action.

        Args:
            client_core: The client core instance
            message: The message that triggered this post-action
        """
        logger.info("Auto-retrieving user statuses after login")
        client_core.presence_service.query_all_user_status()


class FetchMyGroupsPostActionStrategy(PostActionStrategy):
    """Strategy to fetch user's groups and all available groups after successful login."""

    def should_execute(
        self, message: AnyMessage, app_state: "ApplicationState"
    ) -> bool:
        """
        Determine if this post-action should execute.

        Args:
            message: The message that triggered this post-action
            app_state: The current application state

        Returns:
            bool: True if we should execute this post-action
        """
        # Check if this is a successful login response
        if message.type != MessageType.LOGIN_RESPONSE:
            return False

        payload = message.payload
        if not hasattr(payload, "success") or not payload.success:
            return False

        return True

    def execute(self, client_core: "ClientCore", message: AnyMessage) -> None:
        """
        Execute the post-action.

        Args:
            client_core: The client core instance
            message: The message that triggered this post-action
        """
        logger.info("Auto-retrieving user's groups after login")
        # First get the user's groups
        client_core.get_groups()

        # Also get all available groups on the server
        logger.info("Auto-retrieving all available groups after login")
        client_core.get_groups(get_all=True)
