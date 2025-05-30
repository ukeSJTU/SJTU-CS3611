"""
Presence service for client core operations.

This module provides methods for querying user status and managing
presence information.
"""

from typing import TYPE_CHECKING, List, Optional

from src.common.logger import logger
from src.utils.protocol import (
    MessageType,
    QueryUserStatusRequestMessage,
    QueryUserStatusRequestPayload,
)

from .base_services import BaseService

if TYPE_CHECKING:
    from ...state import ApplicationState
    from ..connection import ConnectionManager


class PresenceService(BaseService):
    """
    Service for handling presence and user status operations.

    This service encapsulates the logic for querying user status
    and managing presence information.
    """

    def __init__(
        self, connection_manager: "ConnectionManager", app_state: "ApplicationState"
    ) -> None:
        """
        Initialize the PresenceService.

        Args:
            connection_manager: The connection manager for sending messages
            app_state: Application state instance for reading client state
        """
        super().__init__(connection_manager, app_state)

    def _query_user_status(self, target_user_ids: Optional[List[str]] = None) -> bool:
        """
        Query the status of one or more users.

        Args:
            target_user_ids: Optional list of specific user IDs to query.
                           If None, queries status of all known users.

        Returns:
            bool: True if request was sent successfully
        """
        if not self.is_connected:
            logger.error("PresenceService: Cannot query user status - not connected")
            return False

        if not self.is_authenticated:
            logger.error(
                "PresenceService: Cannot query user status - not authenticated"
            )
            return False

        try:
            # Create user status query request
            payload = QueryUserStatusRequestPayload(
                target_user_ids=target_user_ids or []
            )
            envelope = QueryUserStatusRequestMessage(
                type=MessageType.QUERY_USER_STATUS_REQUEST, payload=payload
            )

            success = self._connection_manager.send_message(envelope)
            if success:
                if target_user_ids:
                    logger.info(
                        f"PresenceService: Sent user status query for {len(target_user_ids)} users"
                    )
                    logger.debug(f"PresenceService: Target users: {target_user_ids}")
                else:
                    logger.info(
                        "PresenceService: Sent user status query for all known users"
                    )
            return success

        except Exception as e:
            logger.error(f"PresenceService: Error querying user status: {e}")
            return False

    def query_specific_user_status(self, user_id: str) -> bool:
        """
        Query the status of a specific user.

        Args:
            user_id: The user ID to query status for

        Returns:
            bool: True if request was sent successfully
        """
        return self._query_user_status([user_id])

    def query_multiple_user_status(self, user_ids: List[str]) -> bool:
        """
        Query the status of multiple specific users.

        Args:
            user_ids: List of user IDs to query status for

        Returns:
            bool: True if request was sent successfully
        """
        if not user_ids:
            logger.warning("PresenceService: No user IDs provided for status query")
            return False

        return self._query_user_status(user_ids)

    def query_all_user_status(self) -> bool:
        """
        Query the status of all users.

        Returns:
            bool: True if request was sent successfully
        """
        return self._query_user_status(None)
