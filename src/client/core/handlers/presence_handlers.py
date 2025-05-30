"""
Heartbeat message handlers.

This module contains handlers for heartbeat-related operations.
"""

from typing import TYPE_CHECKING

from src.common.logger import logger
from src.utils.protocol import HeartbeatResponseMessage, HeartbeatResponsePayload

if TYPE_CHECKING:
    from ...state import ApplicationState


class PresenceHandler:
    """Handler for presence messages."""

    def __init__(self, app_state: "ApplicationState") -> None:
        """
        Initialize the HeartbeatHandler.

        Args:
            app_state: Application state instance.
            crypto_manager: Crypto manager instance.
        """
        self.app_state = app_state

    def handle_heartbeat_response(self, message: HeartbeatResponseMessage) -> None:
        """
        Process heartbeat response.

        Args:
            message: The heartbeat response message.
        """
        _payload: HeartbeatResponsePayload = message.payload
        logger.debug("Received heartbeat response")
        # TODO: the returned server_timestamp could be used for clock synchronization if needed
