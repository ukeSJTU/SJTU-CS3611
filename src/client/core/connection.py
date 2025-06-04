"""
Connection module for client core operations.

This module manages network connections and message dispatching.
"""

import threading
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Callable, Optional

from src.client.core.network_manager import NetworkManager
from src.common.config import ClientConfig
from src.common.exceptions import ProtocolError
from src.common.logger import logger
from src.common.network import pack_message_envelope, parse_json_payload_to_envelope
from src.utils.protocol import (
    AnyMessage,
    HeartbeatRequestMessage,
    HeartbeatRequestPayload,
    MessageType,
)

if TYPE_CHECKING:
    from ..state import ApplicationState


class ConnectionManager:
    """
    Manages network connections and message dispatching.

    This class handles the low-level network communication and routes messages
    to appropriate handlers.
    """

    def __init__(
        self,
        client_config: ClientConfig,
        app_state: "ApplicationState",
    ) -> None:
        """
        Initialize the ConnectionManager.

        Args:
            client_config: The client configuration object.
            app_state: Application state instance.
        """
        self._client_config = client_config
        self.app_state = app_state

        # Network components
        self.network_manager: Optional[NetworkManager] = None

        # Connection state
        self._is_connected: bool = False

        # Heartbeat mechanism
        self._heartbeat_interval: int = 15  # TODO: check if we need to coordinate the interval between client and server
        self._heartbeat_thread: Optional[threading.Thread] = None
        self._stop_heartbeat_event: threading.Event = threading.Event()

        # UI Callbacks
        self.on_connected_ui_callback: Callable[[], None] = lambda: None
        self.on_disconnected_ui_callback: Callable[[str], None] = lambda reason: None
        self.on_error_ui_callback: Callable[[int, str], None] = lambda code, msg: None

        # Client core dispatcher callback (to be set by ClientCore)
        self._client_core_dispatcher: Optional[Callable[[AnyMessage], None]] = None

        logger.debug(
            f"ConnectionManager initialized with app_state: {app_state} and client_config: {client_config}"
        )

    def set_client_core_dispatcher(
        self, dispatcher: Callable[[AnyMessage], None]
    ) -> None:
        """
        Set the client core dispatcher callback.

        Args:
            dispatcher: Callback function to dispatch decoded messages to ClientCore
        """
        self._client_core_dispatcher = dispatcher
        logger.debug("Client core dispatcher callback set")

    def connect(self, host: Optional[str] = None, port: Optional[int] = None) -> bool:
        """
        Connect to the chat server.

        Args:
            host: Server hostname or IP address (overrides config if provided)
            port: Server port number (overrides config if provided)

        Returns:
            bool: True if connection was initiated successfully
        """
        if self._is_connected:
            logger.warning("Already connected to server")
            return True

        # Use provided host/port or fall back to config values
        effective_host = host or self._client_config.server_host
        effective_port = port or self._client_config.server_port

        try:
            # Initialize NetworkManager
            self.network_manager = NetworkManager(
                server_host=effective_host,
                server_port=effective_port,
                tls_config=self._client_config.tls,
                on_data_received_callback=self._handle_received_payload_bytes,
                on_disconnected_callback=self._handle_network_disconnected,
            )

            # Attempt connection
            success = self.network_manager.connect()
            if success:
                self._is_connected = True
                # Start heartbeat mechanism
                self._start_heartbeat()
                # Notify UI
                self.on_connected_ui_callback()
                logger.info(
                    f"Successfully connected to server {effective_host}:{effective_port}"
                )
            else:
                logger.error(f"Failed to connect to {effective_host}:{effective_port}")
                self.network_manager = None

            return success

        except Exception as e:
            logger.error(f"Error connecting to server: {e}")
            self.on_error_ui_callback(0, f"Connection error: {str(e)}")
            return False

    def disconnect(self) -> None:
        """
        Disconnect from the server and clean up resources.
        """
        if not self._is_connected:
            return

        logger.info("Disconnecting from server...")

        # Disconnect network manager
        if self.network_manager:
            self.network_manager.disconnect()
            self.network_manager = None
        else:
            self._is_connected = False
            logger.debug("Connection state cleared on explicit disconnect call.")

        # Stop heartbeat mechanism
        logger.debug("Stopping heartbeat mechanism")
        self._stop_heartbeat()
        logger.debug("Heartbeat mechanism stopped")

        # Update state if not already handled by callback
        if self._is_connected:
            self._is_connected = False
            logger.info("Disconnected from server (direct call cleanup)")

    def send_message(self, message: AnyMessage) -> bool:
        """
        Send a message to the server.

        Here message is an AnyMessage object, which is a union of all possible message types, NOT a private/group message object.

        Args:
            message: The message to send.

        Returns:
            bool: True if message was sent successfully.
        """
        if not self._is_connected or not self.network_manager:
            logger.error("Cannot send message: not connected to server")
            return False

        try:
            # Pack and send message
            network_bytes = pack_message_envelope(message)
            bytes_to_send = (
                network_bytes.length_header + network_bytes.json_payload_bytes
            )
            self.network_manager.queue_send_data(bytes_to_send)
            return True

        except Exception as e:
            logger.error(f"Error sending message: {e}")
            self.on_error_ui_callback(0, f"Message send error: {str(e)}")
            return False

    def _handle_received_payload_bytes(self, json_payload_bytes: bytes) -> None:
        """
        Process received JSON payload bytes from the server.

        This is called by NetworkManager's listener thread.

        Args:
            json_payload_bytes: Raw JSON payload bytes
        """
        try:
            # Parse bytes into AnyMessage
            message = parse_json_payload_to_envelope(json_payload_bytes)
            logger.debug(f"Received message type: {message.type}")

            if self._client_core_dispatcher:
                self._client_core_dispatcher(message)
            else:
                logger.error("Client core dispatcher not set")

        except ProtocolError as e:
            logger.error(f"Protocol error processing received message: {e}")
            self.on_error_ui_callback(e.error_code if e.error_code else 1000, str(e))
        except Exception as e:
            logger.error(f"Unexpected error processing received message: {e}")
            self.on_error_ui_callback(1000, f"Error processing message: {str(e)}")

    def _handle_network_disconnected(self) -> None:
        """
        Handle network disconnection event from NetworkManager.
        """
        if not self._is_connected:  # Avoid multiple calls if already handled
            return

        logger.info("Connection to server lost")
        self._is_connected = False  # Set connection status immediately

        # Notify UI
        self.on_disconnected_ui_callback("Connection lost")

        # Heartbeat mechanism

    def _start_heartbeat(self) -> None:
        """Start the heartbeat thread."""
        if self._heartbeat_thread is not None and self._heartbeat_thread.is_alive():
            return

        self._stop_heartbeat_event.clear()
        self._heartbeat_thread = threading.Thread(
            target=self._heartbeat_loop, name="HeartbeatThread", daemon=True
        )
        self._heartbeat_thread.start()
        logger.debug("Heartbeat thread started")

    def _stop_heartbeat(self) -> None:
        """Stop the heartbeat thread."""
        if self._heartbeat_thread is None or not self._heartbeat_thread.is_alive():
            return

        self._stop_heartbeat_event.set()
        self._heartbeat_thread.join(timeout=2.0)
        self._heartbeat_thread = None
        logger.debug("Heartbeat thread stopped")

    def _heartbeat_loop(self) -> None:
        """Heartbeat loop that sends periodic heartbeat messages."""
        logger.debug("Starting heartbeat loop")

        while not self._stop_heartbeat_event.is_set():
            try:
                # Wait for the specified interval or until stop event
                if self._stop_heartbeat_event.wait(timeout=self._heartbeat_interval):
                    break  # Stop event was set

                # Send heartbeat if still connected and authenticated
                if self._is_connected and self.app_state.is_authenticated():
                    payload = HeartbeatRequestPayload(
                        client_timestamp=datetime.now(UTC)
                    )
                    envelope = HeartbeatRequestMessage(
                        type=MessageType.HEARTBEAT_REQUEST, payload=payload
                    )
                    self.send_message(envelope)
                    logger.debug("Sent heartbeat")

            except Exception as e:
                logger.error(f"Error in heartbeat loop: {e}")

        logger.debug("Heartbeat loop ended")

    @property
    def is_connected(self) -> bool:
        """Check if connected to server."""
        return self._is_connected
