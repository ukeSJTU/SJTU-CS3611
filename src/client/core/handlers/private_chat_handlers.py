"""
Private message handlers.

This module contains handlers for private message-related operations.
"""

from typing import TYPE_CHECKING

from src.common.logger import logger
from src.utils.protocol import (
    PrivateChatMessageSentAckMessage,
    ReceivePrivateChatMessageNotificationMessage,
)
from src.utils.protocol.payloads import (
    PrivateChatMessageSentAckPayload,
    ReceivePrivateChatMessageNotificationPayload,
)

if TYPE_CHECKING:
    from ...state import ApplicationState


class PrivateMessageHandler:
    """Handler for private message-related operations."""

    def __init__(self, app_state: "ApplicationState") -> None:
        """
        Initialize the PrivateMessageHandler.

        Args:
            app_state: Application state instance.
        """
        self.app_state = app_state

    def handle_private_chat_message_sent_ack(
        self, message: PrivateChatMessageSentAckMessage
    ) -> None:
        """
        Process message sent acknowledgment.

        Args:
            message: The message sent acknowledgment.
        """
        payload: PrivateChatMessageSentAckPayload = message.payload
        logger.debug(f"Received message sent ack: {payload.server_message_id}")

        # TODO: add to application state

    def handle_private_message_notification(
        self, message: ReceivePrivateChatMessageNotificationMessage
    ) -> None:
        """
        Process incoming private message notification.

        Args:
            message: The private message notification.
        """
        payload: ReceivePrivateChatMessageNotificationPayload = message.payload  # type: ignore

        # TODO: decrypt the content after implementing signal_manager

        if payload.content.type == "plaintext":
            decrypted_content = payload.content.body
        else:
            logger.error(
                f"PrivateMessageHandler: Unsupported content type: {payload.content.type}"
            )
            return

        logger.info(
            f"Received private message from {payload.sender_username}: {decrypted_content}"
        )

        # TODO: add to application state
