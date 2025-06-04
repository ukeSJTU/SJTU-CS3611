"""
Network manager for the chat client.

This module manages the low-level TCP connection to the server and handles
message framing, sending and receiving data using two separate threads.
"""

import queue
import socket
import ssl
import threading
from typing import Callable, Optional

from streamlit.runtime.scriptrunner import add_script_run_ctx, get_script_run_ctx

from src.common.config import TLSClientConfig
from src.common.exceptions import NetworkError
from src.common.logger import logger
from src.common.network import read_header_sync, recv_all_sync


class NetworkManager:
    """
    Manages the network connection to the chat server.

    This class handles the low-level TCP connection, message framing/unframing,
    and runs dedicated threads for sending and receiving data. It isolates the
    network operations from the rest of the application.
    """

    def __init__(
        self,
        server_host: str,
        server_port: int,
        tls_config: Optional[TLSClientConfig] = None,
        on_data_received_callback: Optional[Callable[[bytes], None]] = None,
        on_disconnected_callback: Optional[Callable[[], None]] = None,
        connect_timeout: float = 10.0,
        socket_timeout: float = 30.0,
    ):
        """
        Initialize the NetworkManager.

        Args:
            server_host: The hostname or IP address of the chat server.
            server_port: The port number of the chat server.
            tls_config: TLS configuration for the client.
            on_data_received_callback: Callback function to process received data.
            on_disconnected_callback: Callback function for disconnection events.
            connect_timeout: Timeout for the initial connection attempt in seconds.
            socket_timeout: Timeout for socket operations in seconds.
        """
        # Server connection parameters
        self._server_host = server_host
        self._server_port = server_port
        self._connect_timeout = connect_timeout
        self._socket_timeout = socket_timeout
        self._tls_config = tls_config if tls_config else TLSClientConfig()

        # Callbacks
        self._on_data_received_callback = on_data_received_callback
        self._on_disconnected_callback = on_disconnected_callback

        # Socket and connection state
        self._socket: Optional[socket.socket] = None
        self._is_connected = False
        self._socket_lock = threading.Lock()

        # Thread control
        self._shutdown_event = threading.Event()
        self._sender_thread: Optional[threading.Thread] = None
        self._listener_thread: Optional[threading.Thread] = None

        # Send queue for thread-safe message sending
        self._send_queue = queue.Queue()

        logger.debug(
            f"NetworkManager initialized for {server_host}:{server_port} with TLS config: {tls_config}"
        )

    def connect(self) -> bool:
        """
        Establish connection to the server.

        Returns:
            bool: True if connection was successful, False otherwise.
        """
        with self._socket_lock:
            if self._is_connected:
                logger.warning("Already connected to the server.")
                return True

            plain_socket: Optional[socket.socket] = None
            try:
                # Create a new socket
                plain_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                plain_socket.settimeout(self._connect_timeout)

                # Connect to the server
                logger.info(f"Connecting to {self._server_host}:{self._server_port}...")
                plain_socket.connect((self._server_host, self._server_port))

                self._socket = plain_socket

                # --- TLS Wrapping ---
                if self._tls_config and self._tls_config.enabled:
                    logger.info("TLS enabled for client. Wrapping socket.")
                    context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)

                    if self._tls_config.ca_file:
                        try:
                            context.load_verify_locations(self._tls_config.ca_file)
                            context.verify_mode = ssl.CERT_REQUIRED
                            logger.debug(f"Using CA file: {self._tls_config.ca_file}")
                        except FileNotFoundError:
                            logger.error(
                                f"TLS CA file not found: {self._tls_config.ca_file}"
                            )
                            if plain_socket:
                                plain_socket.close()
                            return False
                        except ssl.SSLError as e:
                            logger.error(
                                f"Error loading CA file {self._tls_config.ca_file}: {e}"
                            )
                            if plain_socket:
                                plain_socket.close()
                            return False

                    elif self._tls_config.verify_cert:
                        context.load_default_certs(ssl.Purpose.SERVER_AUTH)
                        context.verify_mode = ssl.CERT_REQUIRED
                        logger.debug(
                            "Using system default CAs for server certificate verification."
                        )
                    else:
                        context.check_hostname = False
                        context.verify_mode = ssl.CERT_NONE
                        logger.warning(
                            "TLS certificate verification is DISABLED via config. This is insecure for production."
                        )

                    if self._tls_config.verify_cert:
                        context.check_hostname = True
                    else:
                        context.check_hostname = False

                    server_hostname_for_tls = (
                        self._tls_config.server_hostname or self._server_host
                    )

                    try:
                        self._socket = context.wrap_socket(
                            self._socket, server_hostname=server_hostname_for_tls
                        )
                        logger.info(
                            f"Socket wrapped with TLS. Connected to {self._server_host}:{self._server_port} (TLS)"
                        )
                    except ssl.SSLCertVerificationError as e:
                        logger.error(f"TLS Certificate Verification Error: {e}")
                        if plain_socket:
                            plain_socket.close()
                        return False
                    except ssl.SSLError as e:
                        logger.error(f"TLS Handshake Error: {e}")
                        if plain_socket:
                            plain_socket.close()
                        return False
                else:
                    logger.info(
                        f"Connected to {self._server_host}:{self._server_port} (Plain TCP)"
                    )

                # Set socket timeout for operations after connecting
                self._socket.settimeout(self._socket_timeout)

                # Reset shutdown event in case of reconnection
                self._shutdown_event.clear()

                # Update connection status
                self._is_connected = True

                # Start sender and listener threads
                self._start_threads()
                return True

            except socket.timeout:
                logger.error(
                    f"Connection timeout to {self._server_host}:{self._server_port}"
                )
                if plain_socket:
                    plain_socket.close()
                return False
            except socket.error as e:
                logger.error(
                    f"Socket error connecting to {self._server_host}:{self._server_port}: {e}"
                )
                if plain_socket:
                    plain_socket.close()
                return False
            except Exception as e:
                logger.error(f"Unexpected error connecting to server: {e}")
                if plain_socket:
                    plain_socket.close()
                return False

    def _start_threads(self) -> None:
        """Start the sender and listener threads."""
        # Start sender thread
        self._sender_thread = threading.Thread(
            target=self._sender_loop, name="NetworkSenderThread", daemon=True
        )
        add_script_run_ctx(self._sender_thread, get_script_run_ctx())
        self._sender_thread.start()

        # Start listener thread
        self._listener_thread = threading.Thread(
            target=self._listener_loop, name="NetworkListenerThread", daemon=True
        )
        add_script_run_ctx(self._listener_thread, get_script_run_ctx())
        self._listener_thread.start()

        logger.debug("Sender and listener threads started")

    def is_connected(self) -> bool:
        """
        Check if the connection to the server is active.

        Returns:
            bool: True if connected, False otherwise.
        """
        with self._socket_lock:
            return self._is_connected

    def queue_send_data(self, bytes_to_send: bytes) -> None:
        """
        Queue data to be sent to the server.

        Args:
            bytes_to_send: The bytes to send, should be a complete message with header and payload.
        """
        if not self._is_connected:
            raise NetworkError("Cannot send data: not connected to server")

        self._send_queue.put(bytes_to_send)
        logger.debug(f"Queued {len(bytes_to_send)} bytes for sending")

    def _sender_loop(self) -> None:
        """
        Background thread function for sending queued messages to the server.

        Continuously dequeues messages from the send queue and sends them to the server.
        Handles network errors and disconnection.
        """
        logger.debug("Sender thread started")

        while not self._shutdown_event.is_set():
            try:
                # Get the next message to send, with a timeout to check shutdown periodically
                try:
                    data = self._send_queue.get(timeout=0.5)
                except queue.Empty:
                    continue

                # Send the data
                with self._socket_lock:
                    if not self._is_connected or self._socket is None:
                        logger.warning("Cannot send: disconnected while waiting")
                        continue

                    try:
                        self._socket.sendall(data)
                        logger.debug(f"Sent {len(data)} bytes to server")
                    except socket.error as e:
                        logger.error(f"Socket error during send: {e}")
                        self._handle_disconnect(True)
                        break

                # Mark task as done
                self._send_queue.task_done()

            except Exception as e:
                logger.error(f"Unexpected error in sender thread: {e}")
                self._handle_disconnect(True)
                break

        logger.debug("Sender thread exiting")

    def _listener_loop(self) -> None:
        """
        Background thread function for receiving messages from the server.

        Continuously listens for incoming messages, extracts complete messages
        according to the protocol, and passes them to the callback function.
        """
        logger.debug("Listener thread started")

        while not self._shutdown_event.is_set():
            try:
                # Check if socket is valid
                with self._socket_lock:
                    if not self._is_connected or self._socket is None:
                        logger.warning("Listener found socket disconnected")
                        break

                # Read header (4-byte length prefix)
                json_payload_length = read_header_sync(self._socket)
                if json_payload_length is None:
                    logger.warning("Connection closed by server (header read)")
                    self._handle_disconnect(True)
                    break

                # Read the complete JSON payload based on the length
                json_payload_bytes = recv_all_sync(self._socket, json_payload_length)
                if json_payload_bytes is None:
                    logger.warning("Connection closed by server (payload read)")
                    self._handle_disconnect(True)
                    break

                logger.debug(
                    f"Received message payload of {len(json_payload_bytes)} bytes"
                )

                # Pass the JSON payload to the callback (without the length header)
                if self._on_data_received_callback:
                    self._on_data_received_callback(json_payload_bytes)

            except socket.timeout:
                logger.debug("Socket timeout in listener, continuing...")
                continue
            except NetworkError as e:
                logger.error(f"Network error in listener: {e}")
                # self._handle_disconnect(True)
                # break
                continue
            except socket.error as e:
                logger.error(f"Socket error in listener: {e}")
                self._handle_disconnect(True)
                break
            except Exception as e:
                logger.error(f"Unexpected error in listener thread: {e}")
                self._handle_disconnect(True)
                break

        logger.debug("Listener thread exiting")

    def _handle_disconnect(self, notify: bool = True) -> None:
        """
        Handle disconnection from the server.

        Args:
            notify: Whether to call the on_disconnected_callback.
        """
        with self._socket_lock:
            if not self._is_connected:
                return  # Already disconnected

            # Update state
            self._is_connected = False

            # Close the socket
            if self._socket:
                try:
                    self._socket.close()
                    self._socket = None
                except Exception as e:
                    logger.error(f"Error closing socket: {e}")

        # Set shutdown event to stop threads
        self._shutdown_event.set()

        # Notify client core if requested
        if notify and self._on_disconnected_callback:
            try:
                self._on_disconnected_callback()
            except Exception as e:
                logger.error(f"Error in disconnection callback: {e}")

        logger.info("Disconnected from server")

    def disconnect(self) -> None:
        """
        Explicitly disconnect from the server and clean up resources.
        """
        logger.info("Disconnecting from server...")
        self._handle_disconnect(notify=False)  # Don't notify since this is intentional

        # Wait for threads to terminate
        if self._sender_thread and self._sender_thread.is_alive():
            self._sender_thread.join(timeout=2.0)

        if self._listener_thread and self._listener_thread.is_alive():
            self._listener_thread.join(timeout=2.0)

        self._sender_thread = None
        self._listener_thread = None

        logger.info("Disconnected and cleaned up")

    def __del__(self) -> None:
        """
        Ensure resources are cleaned up when the object is garbage collected.
        """
        try:
            if self._is_connected:
                self.disconnect()
        except Exception as e:
            logger.error(f"Error during NetworkManager cleanup: {e}")
