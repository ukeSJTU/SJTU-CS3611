from typing import Dict, List, Optional

from src.client.core.connection import ConnectionManager
from src.client.core.handlers.auth_handlers import AuthHandler
from src.client.core.handlers.presence_handlers import PresenceHandler
from src.client.core.handlers.private_chat_handlers import PrivateChatHandler
from src.client.core.services.auth_services import (
    AuthService,
    RetrieveUserStatusPostActionStrategy,
)
from src.client.core.services.base_services import PostActionStrategy
from src.client.core.services.persence_services import PresenceService
from src.client.core.services.private_chat_services import PrivateChatService
from src.client.state import ApplicationState
from src.common.config import ClientConfig
from src.common.logger import logger
from src.common.models import UserId
from src.utils.encrypt.signal import SignalProtocolManager
from src.utils.protocol.enums import MessageType
from src.utils.protocol.unions import AnyMessage


class ClientCore:
    """
    The main client core that orchestrates all client operations.

    This class provides a high-level API for the UI layer and coordinates
    between connection management, encryption, and application state.
    """

    def __init__(
        self, client_config: ClientConfig, app_state: Optional[ApplicationState] = None
    ) -> None:
        """
        Initialize the ClientCore.

        Args:
            client_config: The client configuration object.
            app_state: Optional ApplicationState instance. If not provided, a new one will be created.
        """
        self._client_config = client_config

        # Initialize application state
        self.app_state = app_state if app_state is not None else ApplicationState()

        # Initialize connection manager
        self.connection_manager = ConnectionManager(client_config, self.app_state)

        # Set up message dispatcher callback
        self.connection_manager.set_client_core_dispatcher(self._dispatch_message)

        # Initialize signal manager
        # TODO: setup signal manager after successful login
        self.signal_manager: Optional[SignalProtocolManager] = None

        # Initialize services
        self.auth_service = AuthService(self.connection_manager, self.app_state)
        self.presence_service = PresenceService(self.connection_manager, self.app_state)
        self.private_chat_service = PrivateChatService(
            self.connection_manager, self.app_state
        )

        # Initialize handlers
        self.auth_handler = AuthHandler(self.app_state)
        self.presence_handler = PresenceHandler(self.app_state)
        self.private_chat_handler = PrivateChatHandler(self.app_state)

        # Initialize post-action strategies
        self._post_action_strategies: Dict[MessageType, List[PostActionStrategy]] = {
            MessageType.LOGIN_RESPONSE: [
                RetrieveUserStatusPostActionStrategy(),
            ],
        }

    # Connection management

    def connect(self, host: Optional[str] = None, port: Optional[int] = None) -> bool:
        """
        Connect to the chat server.

        Args:
            host: Server hostname or IP address (overrides config if provided, default to config)
            port: Server port number (overrides config if provided, default to config)

        Returns:
            bool: True if connection was initiated successfully
        """
        return self.connection_manager.connect(host, port)

    def disconnect(self) -> None:
        """
        Disconnect from the server and clean up resources.
        """
        self.connection_manager.disconnect()

    @property
    def is_connected(self) -> bool:
        """Check if connected to server."""
        return self.connection_manager.is_connected

    def _dispatch_message(self, message: AnyMessage) -> None:
        """
        Dispatch decoded messages from ConnectionManager to appropriate handlers.

        Args:
            message: The decoded message to process
        """
        try:
            # Authentication responses
            if message.type == MessageType.REGISTER_RESPONSE:
                self.auth_handler.handle_register_response(message)
            elif message.type == MessageType.LOGIN_RESPONSE:
                self.auth_handler.handle_login_response(message)
            elif message.type == MessageType.LOGOUT_RESPONSE:
                self.auth_handler.handle_logout_response(message)

            # Presence responses
            elif message.type == MessageType.HEARTBEAT_RESPONSE:
                self.presence_handler.handle_heartbeat_response(message)
            elif message.type == MessageType.QUERY_USER_STATUS_RESPONSE:
                self.presence_handler.handle_query_user_status_response(message)
            elif message.type == MessageType.USER_STATUS_UPDATE_NOTIFICATION:
                self.presence_handler.handle_user_status_update_notification(message)

            # Private chat responses
            elif message.type == MessageType.PRIVATE_CHAT_MESSAGE_SENT_ACK:
                self.private_chat_handler.handle_private_chat_message_sent_ack(message)
            elif message.type == MessageType.RECEIVE_PRIVATE_CHAT_MESSAGE_NOTIFICATION:
                self.private_chat_handler.handle_private_message_notification(message)

            # Error response
            elif message.type == MessageType.ERROR_RESPONSE:
                logger.error(f"ClientCore: Received error response: {message.payload}")

            else:
                logger.warning(f"ClientCore: Unhandled message type: {message.type}")

            # Execute post-action strategies
            self._execute_post_actions(message)

        except Exception as e:
            logger.error(f"ClientCore: Error dispatching message: {e}")

    # Authentication

    def register(self, username: str, password: str) -> bool:
        """
        Register a new user account and upload the identity public key to the server.

        Args:
            username: Desired username
            password: Password for the account

        Returns:
            bool: True if request was sent successfully
        """
        if not self.is_connected:
            logger.error("ClientCore: Cannot register - not connected to server")
            return False

        try:
            return self.auth_service.register(username, password)

        except Exception as e:
            logger.error(f"ClientCore: Registration coordination error: {e}")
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
            logger.error("ClientCore: Cannot login - not connected to server")
            return False

        try:
            return self.auth_service.login(username, password)

        except Exception as e:
            logger.error(f"ClientCore: Login coordination error: {e}")
            return False

    def logout(self) -> bool:
        """
        Log out from the server.

        Returns:
            bool: True if request was sent successfully
        """

        return self.auth_service.logout()

    def send_private_chat_message(self, recipient_id: UserId, message: str) -> bool:
        """
        Send a private chat message to a recipient.
        """
        return self.private_chat_service.send_private_chat_message(
            recipient_id, message
        )

    def _execute_post_actions(self, message: AnyMessage) -> None:
        """Execute post-action strategies for a given message."""
        strategies = self._post_action_strategies.get(message.type, [])

        for strategy in strategies:
            try:
                if strategy.should_execute(message, self.app_state):
                    strategy.execute(self, message)
            except Exception as e:
                logger.error(
                    f"Error executing post-action strategy {strategy.__class__.__name__}: {e}"
                )
