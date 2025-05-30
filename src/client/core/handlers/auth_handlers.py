"""
Authentication message handlers.

This module contains handlers for authentication-related messages.
"""

from typing import TYPE_CHECKING

from src.common.logger import logger
from src.utils.protocol import (
    LoginResponsePayload,
    LogoutResponsePayload,
    RegisterResponsePayload,
)
from src.utils.protocol.messages import (
    LoginResponseMessage,
    LogoutResponseMessage,
    RegisterResponseMessage,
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

    def handle_register_response(self, message: RegisterResponseMessage) -> None:
        """
        Process registration response then automatically trigger login process.

        Args:
            message: The registration response message.
        """
        payload: RegisterResponsePayload = message.payload
        logger.info(f"Received registration response: {payload.success}")

        # Update application state
        self.app_state.set_registration_result(
            success=payload.success, message=payload.message, user_id=payload.user_id
        )

    def handle_login_response(self, message: LoginResponseMessage) -> None:
        """
        Process login response.

        Args:
            message: The login response message.
        """
        payload: LoginResponsePayload = message.payload
        logger.info(f"Received login response: {payload.success}")

        if payload.success:
            # Update authentication state
            self.app_state.set_authenticated(
                authenticated=True,
                user_id=payload.user_id,
                username=payload.username,
                token=message.token,
            )
        else:
            # Handle login failure
            self.app_state.set_authenticated(
                authenticated=False,
                user_id=None,
                username=None,
                token=None,
            )

    def handle_logout_response(self, message: LogoutResponseMessage) -> None:
        """
        Process logout response.

        Args:
            message: The logout response message.
        """
        payload: LogoutResponsePayload = message.payload
        logger.info(f"Received logout response: {payload.success}")

        # Update authentication state regardless of success
        # (client should consider itself logged out even if server had an issue)
        if payload.success:
            self.app_state.set_authenticated(
                authenticated=False,
                user_id=None,
                username=None,
                token=None,
            )
        else:
            logger.error(
                f"Logout failed: {payload.message}. But continuing to consider client logged out."
            )
            self.app_state.set_authenticated(
                authenticated=False,
                user_id=None,
                username=None,
                token=None,
            )
