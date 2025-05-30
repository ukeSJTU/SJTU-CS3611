"""
Heartbeat message handlers.

This module contains handlers for heartbeat-related operations.
"""

from typing import TYPE_CHECKING

from src.common.logger import logger
from src.common.models import UserStatusInfo
from src.utils.protocol import (
    HeartbeatResponseMessage,
    HeartbeatResponsePayload,
    QueryUserStatusResponseMessage,
    QueryUserStatusResponsePayload,
)
from src.utils.protocol.messages import UserStatusUpdateNotificationMessage
from src.utils.protocol.payloads import UserStatusUpdateNotificationPayload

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

    def handle_query_user_status_response(
        self, message: QueryUserStatusResponseMessage
    ) -> None:
        """
        Process response to user status query.

        Args:
            message: The user status query response.
        """
        payload: QueryUserStatusResponsePayload = message.payload
        logger.debug(f"Received status for {len(payload.results)} users")

        # Update application state
        user_statuses = []

        logger.debug(f"Received status for {len(payload.results)} users")

        for status_info in payload.results:
            # Extract username, with fallback to user_id if not available
            user_status = UserStatusInfo(
                user_id=status_info.user_id,
                username=status_info.username,
                status=status_info.status,
                last_seen=status_info.last_seen,
            )
            logger.info(f"Received status for {user_status}")
            user_statuses.append(user_status)

        # Batch update user statuses
        # self.app_state.update_user_statuses(user_statuses)

    def handle_user_status_update_notification(
        self, message: UserStatusUpdateNotificationMessage
    ) -> None:
        """
        Process user status update notification.

        Args:
            message: The user status update notification.
        """
        payload: UserStatusUpdateNotificationPayload = message.payload
        logger.debug(
            f"User {payload.content.username} status: {payload.content.status}"
        )

        # Update application state
        # self.app_state.update_user_status(
        #     user_id=payload.content.user_id,
        #     username=payload.content.username,
        #     status=payload.content.status,
        # )
