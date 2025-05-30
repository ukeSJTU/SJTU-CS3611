"""
Authentication message handlers.

This module contains handlers for authentication-related messages.
"""

from typing import TYPE_CHECKING

from src.common.logger import logger
from src.utils.protocol import (
    AnyMessage,
    LoginResponsePayload,
    LogoutResponsePayload,
    RegisterResponsePayload,
)

if TYPE_CHECKING:
    from ...state import ApplicationState


class AuthHandler:
    """Handler for authentication-related messages."""

    def __init__(
        self,
        app_state: "ApplicationState",
    ) -> None:
        """
        Initialize the AuthHandler.

        Args:
            app_state: Application state instance.
        """
        self.app_state = app_state

    def handle_register_response(self, message: AnyMessage) -> None:
        """
        Process registration response then automatically trigger login process.

        Args:
            message: The registration response message.
        """
        payload: RegisterResponsePayload = message.payload  # type: ignore
        logger.info(f"Received registration response: {payload.success}")

        # TODO: handle registration response

    def handle_login_response(self, message: AnyMessage) -> None:
        """
        Process login response.

        Args:
            message: The login response message.
        """
        payload: LoginResponsePayload = message.payload  # type: ignore
        logger.info(f"Received login response: {payload.success}")

        if payload.success:
            # Update authentication state
            # TODO: update authentication state
            pass
        else:
            # Handle login failure
            # TODO: handle login failure
            pass

    def handle_logout_response(self, message: AnyMessage) -> None:
        """
        Process logout response.

        Args:
            message: The logout response message.
        """
        payload: LogoutResponsePayload = message.payload  # type: ignore
        logger.info(f"Received logout response: {payload.success}")

        # Update authentication state regardless of success
        # (client should consider itself logged out even if server had an issue)
        # TODO: update authentication state
