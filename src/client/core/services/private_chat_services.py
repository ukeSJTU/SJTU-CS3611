from typing import Optional

from src.client.core.connection import ConnectionManager
from src.client.state import ApplicationState
from src.common.logger import logger
from src.common.models import MessageContent, UserId
from src.utils.encrypt.signal import SignalProtocolManager
from src.utils.protocol.enums import MessageType
from src.utils.protocol.messages import SendPrivateChatMessageRequestMessage
from src.utils.protocol.payloads import SendPrivateChatMessageRequestPayload

from .base_services import BaseService


class PrivateChatService(BaseService):
    """
    Service for handling private chat operations.
    """

    def __init__(
        self,
        connection_manager: ConnectionManager,
        app_state: ApplicationState,
        signal_manager: Optional[SignalProtocolManager] = None,
    ):
        super().__init__(connection_manager, app_state)
        self.signal_manager = signal_manager

    # TODO: may be redundant
    def setup_signal_manager(self, signal_manager: SignalProtocolManager) -> None:
        """
        Setup the signal manager.
        """
        self.signal_manager = signal_manager

    def send_private_chat_message(self, recipient_id: UserId, message: str) -> bool:
        """
        Send a private chat message to a user.

        Args:
            recipient_id: The ID of the recipient
            message: The message to send

        Returns:
            bool: True if request was sent successfully
        """
        # TODO: implement encryption after implementing signal_manager
        # For now, we just send the message as is

        if not self.is_connected:
            logger.error(
                "PrivateChatService: Cannot send private chat - not connected to server"
            )
            return False

        try:
            payload = SendPrivateChatMessageRequestPayload(
                recipient_user_id=recipient_id,
                content=MessageContent(
                    type="plaintext",
                    body=message,
                    # TODO: since this is plaintext for now, there is no need to set the other fields
                ),
            )

            envelope = SendPrivateChatMessageRequestMessage(
                type=MessageType.SEND_PRIVATE_CHAT_MESSAGE_REQUEST,
                payload=payload,
            )

            success = self._connection_manager.send_message(envelope)
            if success:
                logger.info(
                    f"PrivateChatService: Sent private chat message to {recipient_id}"
                )
            else:
                logger.error(
                    f"PrivateChatService: Failed to send private chat message to {recipient_id}"
                )

            return success

        except Exception as e:
            logger.error(f"PrivateChatService: Error creating payload: {e}")
            return False
