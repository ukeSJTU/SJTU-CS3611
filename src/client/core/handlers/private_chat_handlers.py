"""
Private message handlers.

This module contains handlers for private message-related operations.
"""

from typing import TYPE_CHECKING

from src.common.logger import logger
from src.common.models import MessageContent, PrivateChatMessage, UserId
from src.utils.protocol import (
    PrivateChatMessageSentAckMessage,
    ReceivePrivateChatMessageNotificationMessage,
)
from src.utils.protocol.messages import (
    PrivateChatMessageRecallAckMessage,
    ReceivePrivateChatMessageRecallNotificationMessage,
)
from src.utils.protocol.payloads import (
    PrivateChatMessageRecallAckPayload,
    PrivateChatMessageSentAckPayload,
    ReceivePrivateChatMessageNotificationPayload,
    ReceivePrivateChatMessageRecallNotificationPayload,
)

if TYPE_CHECKING:
    from ...state import ApplicationState


class PrivateChatHandler:
    """Handler for private chat-related operations."""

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

        if payload.client_message_id and payload.server_message_id:
            updated_message = self.app_state.confirm_sent_private_message(
                client_message_id=payload.client_message_id,
                server_message_id=payload.server_message_id,
                message_timestamp=payload.message_timestamp,
            )

            if updated_message:
                logger.info(
                    f"Successfully confirmed and updated message: client_id={payload.client_message_id} "
                    f"to server_id={payload.server_message_id}."
                )
            else:
                logger.warning(
                    f"Failed to confirm message with client_id={payload.client_message_id}. "
                    f"It might have already been processed or not found."
                )

        else:
            logger.warning(
                f"Received ack for unknown message: {payload.server_message_id}"
            )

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

        # Create a PrivateChatMessage object from the notification
        try:
            # Convert the protocol MessageContent to our model MessageContent
            message_content = MessageContent(
                type=payload.content.type,
                body=payload.content.body,
                sender_identity_public_key=payload.content.sender_identity_public_key,
                sender_ephemeral_public_key=payload.content.sender_ephemeral_public_key,
                recipient_signed_pre_key_id=payload.content.recipient_signed_pre_key_id,
                recipient_one_time_pre_key_id=payload.content.recipient_one_time_pre_key_id,
                ratchet_header=payload.content.ratchet_header,
            )

            # Get the current user's ID from auth state
            auth_info = self.app_state.get_auth_info()
            current_user_id = auth_info.get("user_id")

            if not current_user_id:
                logger.error("Cannot process received message: user not authenticated")
                return

            # Create the PrivateChatMessage object
            private_message = PrivateChatMessage(
                message_id=payload.server_message_id,
                sender_user_id=UserId(payload.sender_user_id),
                recipient_user_id=UserId(current_user_id),
                content=message_content,
                created_at=payload.message_timestamp,
            )

            # Add the message to application state as a received message
            self.app_state.add_private_message(private_message, is_sent=False)

            logger.debug(
                f"Added received message {payload.server_message_id} to application state"
            )

        except Exception as e:
            logger.error(f"Error processing received message notification: {str(e)}")
            import traceback

            logger.error(traceback.format_exc())

    def handle_private_chat_message_recall_notification(
        self, message: ReceivePrivateChatMessageRecallNotificationMessage
    ) -> None:
        """
        Process incoming private chat message recall notification.

        Args:
            message: The private chat message recall notification.
        """
        payload: ReceivePrivateChatMessageRecallNotificationPayload = message.payload

        logger.info(
            f"Received private chat message recall notification: {payload.server_message_id_to_recall}"
        )

        # Mark the message as recalled in the application state
        recalled_message = self.app_state.mark_private_message_recalled(
            payload.server_message_id_to_recall
        )

        if recalled_message:
            logger.info(
                f"Successfully marked message {payload.server_message_id_to_recall} as recalled"
            )
        else:
            logger.warning(
                f"Failed to mark message {payload.server_message_id_to_recall} as recalled: message not found"
            )

    def handle_private_chat_message_recall_ack(
        self, message: PrivateChatMessageRecallAckMessage
    ) -> None:
        """
        Process incoming private chat message recall acknowledgment.

        Args:
            message: The private chat message recall acknowledgment.
        """
        payload: PrivateChatMessageRecallAckPayload = message.payload

        logger.info(
            f"Received private chat message recall acknowledgment: {payload.recalled_server_message_id}"
        )

        if payload.status:
            # Mark the message as recalled in the application state
            recalled_message = self.app_state.mark_private_message_recalled(
                payload.recalled_server_message_id
            )

            if recalled_message:
                logger.info(
                    f"Successfully marked message {payload.recalled_server_message_id} as recalled"
                )
            else:
                logger.warning(
                    f"Failed to mark message {payload.recalled_server_message_id} as recalled: message not found"
                )
        else:
            logger.warning(
                f"Failed to recall message {payload.recalled_server_message_id}: {payload.status_message}"
            )
